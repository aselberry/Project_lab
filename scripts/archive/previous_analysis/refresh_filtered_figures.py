"""Refresh the four original figures using the >=60-second analysis population."""

from pathlib import Path
import hashlib
import pandas as pd
from python_calamine import CalamineWorkbook
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

R = Path(__file__).resolve().parents[3]
O = R / "output/professor_followup"
A = []
C = []
import sys

sys.path.insert(0, str(R / "scripts/data_cleaning"))
from build import ALIASES

coverage = pd.read_csv(R / "output/file_coverage.csv").set_index("file")
for f in sorted((R / "data/raw").glob("202[234]_??.xlsx")):
    assert hashlib.sha256(f.read_bytes()).hexdigest() == coverage.loc[f.name, "sha256"]
    w = CalamineWorkbook.from_path(str(f))
    cs = [n for n in w.sheet_names if "nextbike" in n.lower() and "rental" in n.lower()]
    rr = w.get_sheet_by_name(cs[0] if len(cs) == 1 else w.sheet_names[0]).to_python()
    d = (
        pd.DataFrame(rr[1:], columns=[str(c).strip() for c in rr[0]])
        .replace("", pd.NA)
        .dropna(how="all")
        .rename(columns=ALIASES)
    )
    w.close()
    st = pd.to_datetime(d.start_time, format="mixed", errors="coerce")
    en = pd.to_datetime(d.end_time, format="mixed", errors="coerce")
    du = pd.to_numeric(d.duration, errors="coerce")
    clock = (du > 0) & (((en - st).dt.total_seconds() - du).abs() == 3600)
    keep = (
        st.notna()
        & en.notna()
        & ((en > st) | clock)
        & (du >= 60)
        & st.between("2022-01-01", "2024-12-31 23:59:59.999999")
    )
    q = pd.DataFrame(
        {
            "date": st[keep].dt.strftime("%Y-%m-%d"),
            "group": d.loc[keep, "coupon_name"]
            .astype("string")
            .str.casefold()
            .map({"éves bérlet": "annual", "havi bérlet": "monthly", "payg": "PAYG"})
            .fillna("other"),
            "origin": d.loc[keep, "start_place_id"]
            .astype("string")
            .str.extract(r"^(\d{4})\s*-", expand=False),
            "destination": d.loc[keep, "end_place_id"]
            .astype("string")
            .str.extract(r"^(\d{4})\s*-", expand=False),
        }
    )
    q["both_station_code"] = q.origin.notna() & q.destination.notna()
    A.append(
        q.groupby(["date", "group"])
        .agg(trips=("group", "size"), station_like_trips=("both_station_code", "sum"))
        .reset_index()
    )
    q["month"] = q.date.str[:7]
    C.append(
        q.groupby("month")
        .origin.nunique()
        .rename("observed_origin_codes")
        .reset_index()
    )
    print(f.name, int(keep.sum()), flush=True)
    del rr, d, q
x = (
    pd.concat(A)
    .groupby(["date", "group"], as_index=False)[["trips", "station_like_trips"]]
    .sum()
)
x.to_csv(O / "daily_filtered_by_group.csv", index=False)
x["month"] = x.date.str[:7]
m = x.groupby(["month", "group"], as_index=False)[["trips", "station_like_trips"]].sum()
m["share"] = m.trips / m.groupby("month").trips.transform("sum")
m.to_csv(O / "monthly_filtered_by_group.csv", index=False)
c = pd.concat(C)
assert not c.month.duplicated().any()
c.to_csv(O / "monthly_filtered_origin_codes.csv", index=False)
a = pd.read_csv(O / "annual_ticket_counts.csv").query("scenario=='at_least_60_seconds'")
actual = (
    x.assign(year=x.date.str[:4].astype(int)).groupby(["year", "group"]).trips.sum()
)
expected = a.set_index(["year", "group"]).trips.sort_index()
assert actual.equals(expected)
plt.rcParams.update(
    {
        "font.family": "DejaVu Serif",
        "font.size": 10,
        "axes.spines.top": False,
        "axes.spines.right": False,
    }
)


def finish(fig, ax, n, note):
    fig.text(
        0.02,
        0.02,
        "Source: original MOL Bubi rental records, 2022–2024. Trips with recorded duration ≥60 seconds.\n"
        + note,
        fontsize=8,
    )
    fig.tight_layout(rect=(0, 0.09, 1, 1))
    fig.savefig(O / f"updated_figure_{n}.png", dpi=200)
    plt.close(fig)


t = m.groupby("month")[["trips", "station_like_trips"]].sum()
dates = pd.to_datetime(t.index)
fig, ax = plt.subplots(figsize=(10, 5.62))
ax.plot(dates, t.trips, color="black", label="All retained trips")
ax.plot(
    dates,
    t.station_like_trips,
    "--",
    color="gray",
    label="Both endpoints have station-code prefixes",
)
ax.axvline(
    pd.Timestamp("2023-01-19"), ls=":", color="gray", label="Price change: 19 Jan 2023"
)
ax.set(ylabel="Number of trips", xlabel="Month", title="Monthly MOL Bubi trips")
ax.legend(fontsize=8)
finish(
    fig,
    ax,
    1,
    "Station-code format is a label proxy, not proof of station operation; BIKE trips remain in total ridership.",
)
fig, ax = plt.subplots(figsize=(10, 5.62))
for group, style, color, label in [
    ("monthly", "-", "black", "Monthly pass"),
    ("annual", "--", "black", "Annual pass"),
    ("PAYG", "-.", "gray", "PAYG"),
    ("other", ":", "gray", "Other products or missing"),
]:
    z = m[m.group == group]
    ax.plot(pd.to_datetime(z.month), 100 * z.share, ls=style, color=color, label=label)
ax.axvline(pd.Timestamp("2023-01-19"), ls=":", color="lightgray")
ax.set(
    ylabel="Share of all retained trips (%)",
    xlabel="Month",
    ylim=(0, 100),
    title="Monthly trip shares by ticket group",
)
ax.legend(fontsize=8)
finish(
    fig,
    ax,
    2,
    "Annual coupons remain separate from annual passes. Case variants are combined within pass labels.",
)
fig, ax = plt.subplots(figsize=(10, 5.62))
tt = t.reset_index()
tt["year"] = tt.month.str[:4]
tt["number"] = tt.month.str[5:].astype(int)
for year, style, color in [
    ("2022", ":", "gray"),
    ("2023", "--", "black"),
    ("2024", "-", "black"),
]:
    z = tt[tt.year == year]
    ax.plot(z.number, z.trips, ls=style, color=color, label=year)
ax.set(
    xticks=range(1, 13),
    xticklabels=[
        "Jan",
        "Feb",
        "Mar",
        "Apr",
        "May",
        "Jun",
        "Jul",
        "Aug",
        "Sep",
        "Oct",
        "Nov",
        "Dec",
    ],
    ylabel="Number of trips",
    xlabel="Calendar month",
    title="Monthly ridership compared across years",
)
ax.legend()
finish(
    fig,
    ax,
    3,
    "Matching months are descriptive comparisons; seasonality, weather and network effects are not statistically controlled.",
)
fig, ax = plt.subplots(figsize=(10, 5.62))
ax.plot(pd.to_datetime(c.month), c.observed_origin_codes, color="black")
ax.set(
    ylabel="Distinct observed origin codes",
    xlabel="Month",
    title="Observed station-code origins",
)
finish(
    fig,
    ax,
    4,
    "Observed codes are not official operating-station counts and do not establish opening or closure dates.",
)
print("Reconciliation passed; refreshed all four figures.", flush=True)
