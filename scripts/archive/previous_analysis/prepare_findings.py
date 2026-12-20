"""Prepare reproducible descriptive figures for the agreed 2022-2024 window."""

from pathlib import Path
import json
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.ticker import PercentFormatter, FuncFormatter

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "output/findings_2022_2024"
OUT.mkdir(exist_ok=True)
d = pd.read_csv(ROOT / "output/daily_trips_by_pass.csv")
d = d[d.date.between("2022-01-01", "2024-12-31")].copy()
d["year"] = d.date.str[:4]
d["month"] = d.date.str[:7]


# Only letter-case variants of the same label are combined. Coupons stay separate.
def group(label):
    return {
        "éves bérlet": "Annual pass",
        "havi bérlet": "Monthly pass",
        "payg": "PAYG",
    }.get(label.strip().casefold(), "Other products or missing")


d["display_group"] = d.pass_type.map(group)
mapping = d[["pass_type", "display_group"]].drop_duplicates().sort_values("pass_type")
mapping.to_csv(OUT / "pass_display_mapping.csv", index=False)
d.to_csv(OUT / "daily_counts_2022_2024.csv", index=False)
daily = d.groupby("date", as_index=False)[["trips", "station_like_trips"]].sum()
assert len(daily) == 1096 and daily.date.nunique() == 1096
assert set(daily.date) == set(
    pd.date_range("2022-01-01", "2024-12-31").strftime("%Y-%m-%d")
)
m = d.groupby("month", as_index=False)[["trips", "station_like_trips"]].sum()
mix = d.groupby(["month", "display_group"], as_index=False).trips.sum()
mix["share"] = mix.trips / mix.groupby("month").trips.transform("sum")
assert (mix.groupby("month").share.sum().sub(1).abs() < 1e-12).all()
annual = d.groupby("year").trips.sum().to_frame("trips")
annual["change_pct"] = annual.trips.pct_change() * 100
for g in ["Annual pass", "Monthly pass", "PAYG", "Other products or missing"]:
    annual[g] = d[d.display_group == g].groupby("year").trips.sum()
    annual[g + " share"] = annual[g] / annual.trips
annual.to_csv(OUT / "annual_summary.csv")
m.to_csv(OUT / "monthly_totals.csv", index=False)
mix.to_csv(OUT / "monthly_pass_mix.csv", index=False)
dates = pd.to_datetime(daily.date)
daily["year"] = dates.dt.year
daily["day_type"] = dates.dt.dayofweek.map(lambda v: "Weekend" if v >= 5 else "Weekday")
weekday = (
    daily.groupby(["year", "day_type"])
    .agg(mean_daily_trips=("trips", "mean"), days=("trips", "size"))
    .reset_index()
)
weekday.to_csv(OUT / "weekday_weekend_summary.csv", index=False)
network = pd.read_csv(ROOT / "output/monthly_observed_network.csv")
network = network[
    (network.side == "start") & network.month.between("2022-01", "2024-12")
]
network.to_csv(OUT / "observed_origin_codes.csv", index=False)
coverage = pd.read_csv(ROOT / "output/file_coverage.csv")
coverage = coverage[coverage.file.between("2022_01.xlsx", "2024_12.xlsx")]
coverage.to_csv(OUT / "coverage.csv", index=False)
assert len(coverage) == 36 and coverage.included_rows.sum() == d.trips.sum()
summary = {
    "start": "2022-01-01",
    "end": "2024-12-31",
    "days": len(daily),
    "raw_rows": int(coverage.raw_rows.sum()),
    "retained_trips": int(d.trips.sum()),
    "excluded_invalid": int(coverage.invalid_timestamp_or_nonpositive_elapsed.sum()),
    "missing_pass": int(coverage.missing_pass.sum()),
    "annual": annual.reset_index().to_dict("records"),
    "observed_origin_first": int(network.iloc[0].distinct_station_like_codes),
    "observed_origin_last": int(network.iloc[-1].distinct_station_like_codes),
    "checks": "PASS: 36 files, complete date presence, annual/monthly/daily reconciliation, shares sum to one",
}
(OUT / "summary.json").write_text(json.dumps(summary, indent=2))
plt.rcParams.update(
    {
        "font.size": 10,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.titlesize": 12,
        "figure.facecolor": "white",
    }
)
colors = {"2022": "#676767", "2023": "#167d8d", "2024": "#b7652d"}


def finish(fig, name):
    fig.tight_layout()
    fig.savefig(OUT / name, dpi=190, bbox_inches="tight")
    plt.close(fig)


x = pd.to_datetime(m.month + "-01")
fig, ax = plt.subplots(figsize=(9, 3.4))
ax.plot(x, m.trips, color="#167d8d", lw=2, label="All retained trips")
ax.plot(
    x,
    m.station_like_trips,
    color="#909090",
    lw=1.2,
    label="Both endpoints have station-like codes",
)
ax.axvline(
    pd.Timestamp("2023-01-19"),
    ls="--",
    color="#b7652d",
    lw=1,
    label="Price change 19 January 2023",
)
ax.set(
    xlabel="Trip start month",
    ylabel="Trips per month",
    title="Monthly ridership across the selected period",
)
ax.yaxis.set_major_formatter(FuncFormatter(lambda v, p: f"{v / 1000:.0f}k"))
ax.legend(fontsize=8, loc="upper left")
ax.xaxis.set_major_locator(mdates.MonthLocator(interval=6))
ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
finish(fig, "01_monthly_totals.png")
p = mix.pivot(index="month", columns="display_group", values="share").fillna(0)
fig, ax = plt.subplots(figsize=(9, 3.5))
for g, col in [
    ("Monthly pass", "#167d8d"),
    ("Annual pass", "#b7652d"),
    ("PAYG", "#676767"),
    ("Other products or missing", "#98922b"),
]:
    ax.plot(pd.to_datetime(p.index + "-01"), p[g], label=g, color=col, lw=1.8)
ax.axvline(pd.Timestamp("2023-01-19"), ls="--", color="#777777", lw=0.9)
ax.set(
    xlabel="Trip start month",
    ylabel="Share of retained trips",
    title="Monthly trip shares by product group",
    ylim=(0, 1),
)
ax.yaxis.set_major_formatter(PercentFormatter(1))
ax.legend(fontsize=8, loc="upper right")
ax.xaxis.set_major_locator(mdates.MonthLocator(interval=6))
ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
finish(fig, "02_pass_shares.png")
fig, ax = plt.subplots(figsize=(9, 3.1))
for y in ["2022", "2023", "2024"]:
    z = m[m.month.str.startswith(y)]
    ax.plot(z.month.str[5:].astype(int), z.trips, lw=1.8, color=colors[y], label=y)
ax.set(
    xlabel="Calendar month",
    ylabel="Trips per month",
    title="Matching calendar months across years",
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
)
ax.yaxis.set_major_formatter(FuncFormatter(lambda v, p: f"{v / 1000:.0f}k"))
ax.legend(fontsize=9)
finish(fig, "03_same_months.png")
fig, ax = plt.subplots(figsize=(9, 2.6))
ax.plot(
    pd.to_datetime(network.month + "-01"),
    network.distinct_station_like_codes,
    color="#676767",
    lw=1.8,
)
ax.set(
    xlabel="Trip start month",
    ylabel="Distinct observed origin codes",
    title="Observed station-like origin codes as a network diagnostic",
)
ax.xaxis.set_major_locator(mdates.MonthLocator(interval=6))
ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
finish(fig, "04_network_context.png")
print(json.dumps(summary, indent=2))
