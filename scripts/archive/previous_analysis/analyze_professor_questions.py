"""Reproducible descriptive follow-up; preserves original baseline outputs."""

from pathlib import Path
import hashlib, json, re
import pandas as pd
from python_calamine import CalamineWorkbook

R = Path(__file__).resolve().parents[3]
O = R / "output/professor_followup"
O.mkdir(exist_ok=True)
import sys

sys.path.insert(0, str(R / "scripts/data_cleaning"))
from build import ALIASES

coverage = pd.read_csv(R / "output/file_coverage.csv").set_index("file")
annual = []
endpoint = []
station = []
users = []
audit = []


def kind(s):
    s = s.astype("string")
    return (
        pd.Series("other", index=s.index)
        .mask(s.isna(), "missing")
        .mask(s.str.match(r"^BIKE", case=False, na=False), "BIKE")
        .mask(s.str.match(r"^\d{4}\s*-", na=False), "station_code")
    )


for f in sorted((R / "data/raw").glob("202[234]_??.xlsx")):
    assert hashlib.sha256(f.read_bytes()).hexdigest() == coverage.loc[f.name, "sha256"]
    w = CalamineWorkbook.from_path(str(f))
    ns = w.sheet_names
    cs = [n for n in ns if "nextbike" in n.lower() and "rental" in n.lower()]
    rows = w.get_sheet_by_name(cs[0] if len(cs) == 1 else ns[0]).to_python()
    d = (
        pd.DataFrame(rows[1:], columns=[str(c).strip() for c in rows[0]])
        .replace("", pd.NA)
        .dropna(how="all")
        .rename(columns=ALIASES)
    )
    w.close()
    start = pd.to_datetime(d.start_time, format="mixed", errors="coerce")
    end = pd.to_datetime(d.end_time, format="mixed", errors="coerce")
    dur = pd.to_numeric(d.duration, errors="coerce")
    clock = (dur > 0) & (((end - start).dt.total_seconds() - dur).abs() == 3600)
    keep = (
        start.notna()
        & end.notna()
        & ((end > start) | clock)
        & start.between("2022-01-01", "2024-12-31 23:59:59.999999")
    )
    assert int(keep.sum()) == coverage.loc[f.name, "included_rows"]
    d = d.loc[keep].copy()
    d["duration_seconds"] = dur[keep]
    d["date"] = start[keep].dt.strftime("%Y-%m-%d")
    d["year"] = start[keep].dt.year
    d["ticket"] = d.coupon_name.astype("string").fillna("__MISSING__")
    fold = d.ticket.str.casefold()
    d["group"] = fold.map(
        {"éves bérlet": "annual", "havi bérlet": "monthly", "payg": "PAYG"}
    ).fillna("other")
    d["origin_kind"] = kind(d.start_place_id)
    d["destination_kind"] = kind(d.end_place_id)
    d["code"] = d.start_place_id.astype("string").str.extract(
        r"^(\d{4})\s*-", expand=False
    )
    audit.append(
        {
            "file": f.name,
            "baseline": len(d),
            "missing_duration": int(d.duration_seconds.isna().sum()),
            "under_60": int((d.duration_seconds < 60).sum()),
            "negative_duration": int((d.duration_seconds < 0).sum()),
        }
    )
    for scenario, x in [
        ("baseline", d),
        ("at_least_60_seconds", d[d.duration_seconds >= 60]),
    ]:
        for dest, cols in [
            (annual, ["year", "group"]),
            (endpoint, ["year", "origin_kind", "destination_kind"]),
            (station, ["year", "code"]),
        ]:
            g = (
                x.groupby(cols, dropna=False)
                .agg(
                    trips=("ticket", "size"),
                    annual_trips=("group", lambda z: (z == "annual").sum()),
                )
                .reset_index()
            )
            g["scenario"] = scenario
            dest.append(g)
        # Day-level states avoid imposing an arbitrary order on simultaneous/mixed ticket use.
        g = (
            x.groupby(["cust_id", "date", "group"])
            .size()
            .unstack(fill_value=0)
            .reset_index()
        )
        g["scenario"] = scenario
        users.append(g)
    print(f.name, len(d), int((d.duration_seconds < 60).sum()), flush=True)
    del rows, d
pd.DataFrame(audit).to_csv(O / "source_checks.csv", index=False)


def save(parts, keys, name):
    g = (
        pd.concat(parts)
        .groupby(keys, dropna=False)[["trips", "annual_trips"]]
        .sum()
        .reset_index()
    )
    g.to_csv(O / name, index=False)
    return g


a = save(annual, ["scenario", "year", "group"], "annual_ticket_counts.csv")
e = save(
    endpoint,
    ["scenario", "year", "origin_kind", "destination_kind"],
    "endpoint_classification.csv",
)
s = save(station, ["scenario", "year", "code"], "station_year_counts.csv")
s["annual_share"] = s.annual_trips / s.trips
s.to_csv(O / "station_year_counts.csv", index=False)
u = pd.concat(users).fillna(0)
u = u.groupby(["scenario", "cust_id", "date"], as_index=False)[
    ["annual", "monthly", "PAYG", "other"]
].sum()
summ = []
timing = []
continuity = []
for scenario, z in u.groupby("scenario"):
    z = z.sort_values(["cust_id", "date"])
    z["year"] = z.date.str[:4]
    for year, t in z.groupby("year"):
        continuity.append(
            {
                "scenario": scenario,
                "year": year,
                "observed_customer_ids": t.cust_id.nunique(),
            }
        )
    ysets = {y: set(t.cust_id) for y, t in z.groupby("year")}
    for y1, y2 in [("2022", "2023"), ("2023", "2024"), ("2022", "2024")]:
        continuity.append(
            {
                "scenario": scenario,
                "year": y1 + " & " + y2,
                "observed_customer_ids": len(ysets[y1] & ysets[y2]),
            }
        )
    mixed = (z.annual > 0) & (z.monthly > 0)
    q = z[(z.annual > 0) | (z.monthly > 0)].copy()
    q["state"] = (q.annual > 0).map({True: "annual", False: "monthly"})
    q.loc[(q.annual > 0) & (q.monthly > 0), "state"] = "mixed"
    # Mixed days remain barriers: do not infer a direct transition across an ambiguous day.
    q["prev"] = q.groupby("cust_id").state.shift()
    q["previous_date"] = q.groupby("cust_id").date.shift()
    forward = q[(q.state == "annual") & (q.prev == "monthly")]
    back = q[(q.state == "monthly") & (q.prev == "annual")]
    first = forward.groupby("cust_id").date.min()
    backs = back.merge(
        first.rename("first_forward"), left_on="cust_id", right_index=True
    )
    backs = backs[backs.date > backs.first_forward]
    for label, t in [
        ("monthly_to_annual", forward),
        ("annual_to_monthly_after_forward", backs),
    ]:
        b = t.copy()
        b["month"] = b.date.str[:7]
        g = (
            b.groupby("month")
            .agg(
                transition_events=("cust_id", "size"),
                customer_ids=("cust_id", "nunique"),
            )
            .reset_index()
        )
        g["scenario"] = scenario
        g["direction"] = label
        timing.append(g)
    # Stronger evidence: each ticket type used on >=2 distinct dates, still descriptive.
    nd = q.groupby(["cust_id", "state"]).size().unstack(fill_value=0)
    strong = set(nd.index[(nd.get("annual", 0) >= 2) & (nd.get("monthly", 0) >= 2)])
    summ.append(
        {
            "scenario": scenario,
            "customer_ids": z.cust_id.nunique(),
            "monthly_users": z.loc[z.monthly > 0, "cust_id"].nunique(),
            "annual_users": z.loc[z.annual > 0, "cust_id"].nunique(),
            "mixed_monthly_annual_days": int(mixed.sum()),
            "mixed_day_customer_ids": z.loc[mixed, "cust_id"].nunique(),
            "monthly_to_annual_events": len(forward),
            "monthly_to_annual_customer_ids": len(first),
            "forward_users_both_types_on_2plus_days": len(set(first.index) & strong),
            "switchback_customer_ids": backs.cust_id.nunique(),
            "first_forward_before_price_change": int((first < "2023-01-19").sum()),
            "first_forward_on_after_price_change": int((first >= "2023-01-19").sum()),
        }
    )
pd.DataFrame(summ).to_csv(O / "switching_summary.csv", index=False)
pd.concat(timing).to_csv(O / "switching_monthly.csv", index=False)
pd.DataFrame(continuity).to_csv(O / "customer_id_continuity.csv", index=False)
# Individual customer IDs are intentionally not exported.
print(json.dumps(summ, indent=2), flush=True)
