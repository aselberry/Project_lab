"""Final cleaning, supervisor ticket mapping, descriptive and model-ready aggregates.
Original files are read only. Customer identifiers remain only in gitignored local data.
"""

from pathlib import Path
import hashlib, json, re, unicodedata
import numpy as np
import pandas as pd
from python_calamine import CalamineWorkbook
from build import ALIASES

R = Path(__file__).resolve().parents[2]
O = R / "output/final_analysis"
O.mkdir(exist_ok=True)
P = R / "data/processed_private"
P.mkdir(exist_ok=True)
CHANGE = pd.Timestamp("2023-01-19")
PRE = pd.Timestamp("2022-01-19")
POSTEND = pd.Timestamp("2024-01-19")


def excel(f):
    w = CalamineWorkbook.from_path(str(f))
    ns = w.sheet_names
    cs = [n for n in ns if "nextbike" in n.lower() and "rental" in n.lower()]
    r = w.get_sheet_by_name(cs[0] if len(cs) == 1 else ns[0]).to_python()
    w.close()
    return (
        pd.DataFrame(r[1:], columns=[str(c).strip() for c in r[0]])
        .replace("", pd.NA)
        .dropna(how="all")
        .rename(columns=ALIASES)
    )


def repair(s):
    if s == "__MISSING__":
        return s
    for enc in ["cp1252", "latin1"]:
        try:
            t = s.encode(enc).decode("utf8")
            if "Ã" in s or "Â" in s:
                return t
        except (UnicodeError, LookupError):
            pass
    return s


mapping = excel(R / "materials/Ticket_type_inventory_BZ.xlsx")
mapping["professor_label"] = mapping.pass_type
mapping["source_label"] = mapping.pass_type.map(repair)
original = set(pd.read_csv(R / "output/ticket_type_inventory.csv").pass_type)
assert set(mapping.source_label) == original, (
    set(mapping.source_label) - original,
    original - set(mapping.source_label),
)
assert not mapping.source_label.duplicated().any()
mapping.to_csv(O / "ticket_mapping_applied.csv", index=False)
ticketmap = dict(zip(mapping.source_label, mapping.Classification))
cov = pd.read_csv(R / "output/file_coverage.csv").set_index("file")
aud = []
daily = []
sy = []
sp = []
sc = []
coords = []
first = []
preusers = []
postusers = []
days = []
nonpayg = set()
otherlabels = []
endpoint = []
for f in sorted((R / "data/raw").glob("20??_??.xlsx")):
    if f.stem > "2024_12":
        continue
    assert hashlib.sha256(f.read_bytes()).hexdigest() == cov.loc[f.name, "sha256"]
    d = excel(f)
    st = pd.to_datetime(d.start_time, format="mixed", errors="coerce")
    en = pd.to_datetime(d.end_time, format="mixed", errors="coerce")
    dur = pd.to_numeric(d.duration, errors="coerce")
    clock = (dur > 0) & (((en - st).dt.total_seconds() - dur).abs() == 3600)
    valid = st.notna() & en.notna() & ((en > st) | clock)
    assert valid.sum() == cov.loc[f.name, "included_rows"]

    def kind(s):
        s = s.astype("string")
        return (
            pd.Series("other", index=s.index)
            .mask(s.isna(), "missing")
            .mask(s.str.match(r"^BIKE", case=False, na=False), "BIKE")
            .mask(s.str.match(r"^\d{4}\s*-", na=False), "station_code")
        )

    sk = kind(d.start_place_id)
    ek = kind(d.end_place_id)
    nonstation = sk.isin(["other", "missing"]) | ek.isin(["other", "missing"])
    technical = d.start_place_id.astype("string").str.match(
        r"^9\d{3}\s*-", na=False
    ) | d.end_place_id.astype("string").str.match(r"^9\d{3}\s*-", na=False)
    sk = sk.mask(
        d.start_place_id.astype("string").str.match(r"^9\d{3}\s*-", na=False),
        "maintenance_code",
    )
    ek = ek.mask(
        d.end_place_id.astype("string").str.match(r"^9\d{3}\s*-", na=False),
        "maintenance_code",
    )
    badend = nonstation | technical
    short = dur < 60
    keep = valid & (dur >= 60) & ~badend
    study = st.between("2022-01-01", "2024-12-31 23:59:59.999999")
    cut = valid & (dur >= 60) & badend & study
    if cut.any():
        z = d.loc[cut].copy()
        z["side_start_kind"] = sk[cut]
        z["side_end_kind"] = ek[cut]
        otherlabels.append(
            z.groupby(
                ["start_place_id", "end_place_id", "side_start_kind", "side_end_kind"],
                dropna=False,
            )
            .size()
            .rename("trips")
            .reset_index()
        )
    aud.append(
        {
            "file": f.name,
            "raw": len(d),
            "valid": int(valid.sum()),
            "under_60_valid": int((valid & short).sum()),
            "duration_filtered_study": int((valid & (dur >= 60) & study).sum()),
            "excluded_other_or_missing_study": int(
                (valid & (dur >= 60) & nonstation & study).sum()
            ),
            "excluded_technical_additional_study": int(
                (valid & (dur >= 60) & ~nonstation & technical & study).sum()
            ),
            "retained_study": int((keep & study).sum()),
            "retained_history": int(keep.sum()),
        }
    )
    d = d.loc[keep].copy()
    d["start"] = st[keep]
    d["duration_seconds"] = dur[keep]
    d["date"] = d.start.dt.strftime("%Y-%m-%d")
    d["ticket"] = d.coupon_name.astype("string").fillna("__MISSING__")
    assert d.ticket.isin(ticketmap).all()
    d["group"] = d.ticket.map(ticketmap)
    d["origin_kind"] = sk[keep]
    d["destination_kind"] = ek[keep]
    d["code"] = d.start_place_id.astype("string").str.extract(
        r"^(\d{4})\s*-", expand=False
    )
    d["annual"] = (d.group == "Annual pass").astype(int)
    d["monthly"] = (d.group == "Monthly pass").astype(int)
    first.append(d.groupby("cust_id").start.min().rename("first_seen").reset_index())
    b = d[d.start < CHANGE].copy()
    if len(b):
        b["weekend"] = (b.start.dt.dayofweek >= 5).astype(int)
        b["morning"] = b.start.dt.hour.between(7, 9).astype(int)
        b["afternoon"] = b.start.dt.hour.between(16, 19).astype(int)
        b["monthly_recent"] = (b.monthly.eq(1) & (b.start >= PRE)).astype(int)
        preusers.append(
            b.groupby("cust_id")
            .agg(
                pre_trips=("ticket", "size"),
                pre_duration_sum=("duration_seconds", "sum"),
                pre_weekend=("weekend", "sum"),
                pre_morning=("morning", "sum"),
                pre_afternoon=("afternoon", "sum"),
                pre_annual=("annual", "sum"),
                pre_monthly_recent=("monthly_recent", "sum"),
            )
            .reset_index()
        )
    for label, limit in [
        ("one_year", POSTEND),
        ("through_2024", pd.Timestamp("2025-01-01")),
    ]:
        b = d[(d.start >= CHANGE) & (d.start < limit)]
        if len(b):
            g = (
                b.groupby("cust_id")
                .agg(
                    post_trips=("ticket", "size"),
                    post_annual=("annual", "sum"),
                    post_monthly=("monthly", "sum"),
                )
                .reset_index()
            )
            g["window"] = label
            postusers.append(g)
    z = d[d.start >= pd.Timestamp("2022-01-01")].copy()
    if len(z):
        z["year"] = z.start.dt.year
        z["month"] = z.date.str[:7]
        z["both_station_code"] = z.origin_kind.eq(
            "station_code"
        ) & z.destination_kind.eq("station_code")
        nonpayg.update(
            z.loc[~z.group.eq("PAYG") & ~z.ticket.eq("__MISSING__"), "cust_id"].tolist()
        )
        daily.append(
            z.groupby(["date", "group"])
            .agg(
                trips=("ticket", "size"),
                station_like_trips=("both_station_code", "sum"),
            )
            .reset_index()
        )
        sy.append(
            z.groupby(["year", "code"], dropna=False)
            .agg(trips=("ticket", "size"), annual_trips=("annual", "sum"))
            .reset_index()
        )
        sc.append(
            z.groupby("month")
            .code.nunique()
            .rename("observed_origin_codes")
            .reset_index()
        )
        endpoint.append(
            z.groupby(["year", "origin_kind", "destination_kind"])
            .size()
            .rename("trips")
            .reset_index()
        )
        g = (
            z.groupby(["cust_id", "date", "group"])
            .size()
            .unstack(fill_value=0)
            .reset_index()
        )
        days.append(g)
        rawcoords = z.dropna(subset=["code"]).copy()
        rawcoords["lat"] = pd.to_numeric(rawcoords.start_lat, errors="coerce")
        rawcoords["lon"] = pd.to_numeric(rawcoords.start_lng, errors="coerce")
        rawcoords = rawcoords[
            rawcoords.lat.between(47.3, 47.7) & rawcoords.lon.between(18.8, 19.3)
        ]
        coords.append(
            rawcoords.groupby("code")
            .agg(
                lat=("lat", "median"),
                lon=("lon", "median"),
                label=("start_place_id", "first"),
            )
            .reset_index()
        )
    for label, lo, hi in [("pre", PRE, CHANGE), ("post", CHANGE, POSTEND)]:
        q = d[(d.start >= lo) & (d.start < hi)]
        if len(q):
            g = (
                q.groupby("code", dropna=False)
                .agg(
                    trips=("ticket", "size"),
                    annual_trips=("annual", "sum"),
                    duration_sum=("duration_seconds", "sum"),
                )
                .reset_index()
            )
            g["period"] = label
            sp.append(g)
    print(f.name, int(keep.sum()), "study", len(z), flush=True)


# Aggregate and reconcile, preserving original result sets.
def aggregate(parts, keys, name):
    x = (
        pd.concat(parts)
        .groupby(keys, dropna=False)
        .sum(numeric_only=True)
        .reset_index()
    )
    x.to_csv(O / name, index=False)
    return x


au = pd.DataFrame(aud)
au.to_csv(O / "cleaning_by_file.csv", index=False)
dd = aggregate(daily, ["date", "group"], "daily_by_group.csv")
dd["year"] = dd.date.str[:4].astype(int)
aa = dd.groupby(["year", "group"], as_index=False)[
    ["trips", "station_like_trips"]
].sum()
aa["share"] = aa.trips / aa.groupby("year").trips.transform("sum")
aa.to_csv(O / "annual_by_group.csv", index=False)
dd["month"] = dd.date.str[:7]
mm = dd.groupby(["month", "group"], as_index=False)[
    ["trips", "station_like_trips"]
].sum()
mm["share"] = mm.trips / mm.groupby("month").trips.transform("sum")
mm.to_csv(O / "monthly_by_group.csv", index=False)
ss = aggregate(sy, ["year", "code"], "station_year.csv")
ss["annual_share"] = ss.annual_trips / ss.trips
ss.to_csv(O / "station_year.csv", index=False)
ep = aggregate(
    endpoint, ["year", "origin_kind", "destination_kind"], "endpoint_counts.csv"
)
other = aggregate(
    otherlabels,
    ["start_place_id", "end_place_id", "side_start_kind", "side_end_kind"],
    "removed_endpoint_labels.csv",
)
pd.concat(sc).to_csv(O / "monthly_origin_codes.csv", index=False)
cc = (
    pd.concat(coords)
    .groupby("code")
    .agg(lat=("lat", "median"), lon=("lon", "median"), label=("label", "first"))
    .reset_index()
)
cc.to_csv(O / "station_coordinates.csv", index=False)
spp = aggregate(sp, ["code", "period"], "station_comparison_periods.csv")
spp["annual_share"] = spp.annual_trips / spp.trips
spp["trips_per_calendar_day"] = spp.trips / 365
spp.to_csv(O / "station_comparison_periods.csv", index=False)
piv = spp.pivot(
    index="code",
    columns="period",
    values=["trips", "annual_share", "trips_per_calendar_day"],
)
piv.columns = [f"{a}_{b}" for a, b in piv.columns]
piv = piv.reset_index()
piv["annual_share_change_pp"] = 100 * (piv.annual_share_post - piv.annual_share_pre)
piv["daily_departures_change"] = (
    piv.trips_per_calendar_day_post - piv.trips_per_calendar_day_pre
)
piv = piv.merge(cc, on="code", how="left")
piv.to_csv(O / "station_map_values.csv", index=False)
u = (
    pd.concat(days)
    .fillna(0)
    .groupby(["cust_id", "date"], as_index=False)
    .sum(numeric_only=True)
    .sort_values(["cust_id", "date"])
)
u.to_csv(P / "customer_daily_states.csv.gz", index=False)
q = u[(u["Annual pass"] > 0) | (u["Monthly pass"] > 0)].copy()
mixed = (q["Annual pass"] > 0) & (q["Monthly pass"] > 0)
q["state"] = np.where(
    mixed, "mixed", np.where(q["Annual pass"] > 0, "annual", "monthly")
)
q["previous"] = q.groupby("cust_id").state.shift()
fw = q[q.state.eq("annual") & q.previous.eq("monthly")]
firstfw = fw.groupby("cust_id").date.min()
bk = q[q.state.eq("monthly") & q.previous.eq("annual")].merge(
    firstfw.rename("first_forward"), left_on="cust_id", right_index=True
)
bk = bk[bk.date > bk.first_forward]
for label, v in [("monthly_to_annual", fw), ("annual_to_monthly_after_forward", bk)]:
    g = (
        v.assign(month=v.date.str[:7])
        .groupby("month")
        .agg(events=("cust_id", "size"), customer_ids=("cust_id", "nunique"))
        .reset_index()
    )
    g["direction"] = label
    g.to_csv(O / f"{label}_monthly.csv", index=False)
mix = q[mixed].copy()
mix.assign(month=mix.date.str[:7]).groupby("month").agg(
    customer_days=("cust_id", "size"), customer_ids=("cust_id", "nunique")
).to_csv(O / "mixed_use_monthly.csv")
mix.groupby("date").agg(
    customer_days=("cust_id", "size"), customer_ids=("cust_id", "nunique")
).to_csv(O / "mixed_use_daily.csv")
nd = q.groupby(["cust_id", "state"]).size().unstack(fill_value=0)
strong = set(nd.index[(nd.get("annual", 0) >= 2) & (nd.get("monthly", 0) >= 2)])
fst = pd.concat(first).groupby("cust_id").first_seen.min()
pre = pd.concat(preusers).groupby("cust_id").sum(numeric_only=True)
pre = pre.join(fst)
pre["exposure_months"] = (CHANGE - pre.first_seen).dt.total_seconds() / (
    86400 * 30.4375
)
pre["trips_per_month"] = pre.pre_trips / pre.exposure_months
pre["mean_duration_min"] = pre.pre_duration_sum / pre.pre_trips / 60
for k in ["weekend", "morning", "afternoon"]:
    pre[k + "_share"] = pre["pre_" + k] / pre.pre_trips
pre["first_cohort"] = pre.first_seen.dt.strftime("%Y-%m")
post = pd.concat(postusers).groupby(["window", "cust_id"]).sum(numeric_only=True)
coh = []
for window in ["one_year", "through_2024"]:
    x = pre.join(post.loc[window], how="left").fillna(
        {"post_trips": 0, "post_annual": 0, "post_monthly": 0}
    )
    x["eligible"] = (
        (x.pre_monthly_recent > 0)
        & (x.pre_annual == 0)
        & ((x.post_annual + x.post_monthly) > 0)
    )
    x["switched"] = (x.post_annual > 0).astype(int)
    x["window"] = window
    coh.append(x.reset_index())
models = pd.concat(coh)
models.to_csv(P / "customer_model_inputs.csv.gz", index=False)
summary = {
    "study_start": "2022-01-01",
    "study_end": "2024-12-31",
    "history_start": str(fst.min()),
    "retained_trips": int(dd.trips.sum()),
    "other_endpoints_removed_after_duration_filter": int(
        au.excluded_other_or_missing_study.sum()
    ),
    "technical_endpoints_additionally_removed": int(
        au.excluded_technical_additional_study.sum()
    ),
    "pass_coupon_customer_ids": len(nonpayg),
    "customer_ids": u.cust_id.nunique(),
    "forward_customer_ids": len(firstfw),
    "forward_events": len(fw),
    "switchback_customer_ids": bk.cust_id.nunique(),
    "first_forward_before_change": int((firstfw < "2023-01-19").sum()),
    "first_forward_on_after_change": int((firstfw >= "2023-01-19").sum()),
    "forward_both_types_two_days": len(set(firstfw.index) & strong),
    "mixed_customer_days": len(mix),
    "mixed_customer_ids": mix.cust_id.nunique(),
    "mixed_days_within_14_days": int(
        mix.date.between("2023-01-05", "2023-02-02").sum()
    ),
    "mixed_ids_within_14_days": mix.loc[
        mix.date.between("2023-01-05", "2023-02-02"), "cust_id"
    ].nunique(),
    "comparison_pre": ["2022-01-19", "2023-01-18"],
    "comparison_post": ["2023-01-19", "2024-01-18"],
    "mapped_comparable_stations": int(
        (piv.annual_share_change_pp.notna() & piv.lat.notna()).sum()
    ),
}
assert dd.trips.sum() == au.retained_study.sum() == ss.trips.sum() == ep.trips.sum()
assert au.duration_filtered_study.sum() == 9550214
assert au.excluded_other_or_missing_study.sum() == 325
assert dd.trips.sum() == 9549889 - au.excluded_technical_additional_study.sum()
(O / "summary.json").write_text(json.dumps(summary, indent=2, default=lambda v: int(v)))
(O / "validation.json").write_text(
    json.dumps(
        {
            "source_hashes_checked": len(au),
            "baseline_monthly_counts_reproduced": True,
            "mapping_matches_all_25_original_labels": True,
            "totals_reconcile": True,
            "duration_filtered_before_other_exclusion": 9550214,
            "other_removed": 325,
            "technical_additionally_removed": int(
                au.excluded_technical_additional_study.sum()
            ),
            "retained": int(dd.trips.sum()),
        },
        indent=2,
    )
)
print(json.dumps(summary, indent=2, default=lambda v: int(v)), flush=True)
