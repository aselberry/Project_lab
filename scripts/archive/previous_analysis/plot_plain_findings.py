"""Restyle the verified descriptive outputs without changing the data."""

from pathlib import Path
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.ticker import PercentFormatter, FuncFormatter

ROOT = Path(__file__).resolve().parents[3]
SRC = ROOT / "output/findings_2022_2024"
OUT = SRC / "word_and_figures"
OUT.mkdir(exist_ok=True)
plt.rcParams.update(
    {
        "font.family": "serif",
        "font.size": 10,
        "axes.titlesize": 11,
        "axes.titleweight": "normal",
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.linewidth": 0.7,
        "lines.linewidth": 1.2,
        "legend.frameon": False,
        "figure.facecolor": "white",
    }
)


def date_axis(ax):
    ax.xaxis.set_major_locator(mdates.MonthLocator(bymonth=[1, 7]))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
    ax.set_xlim(pd.Timestamp("2022-01-01"), pd.Timestamp("2024-12-31"))


def save(fig, ax, name, caption):
    ax.set_xlabel("Month")
    fig.tight_layout(rect=(0, 0.08, 1, 1))
    fig.text(0.1, 0.015, caption, fontsize=8, va="bottom")
    fig.savefig(OUT / name, dpi=300)
    plt.close(fig)


m = pd.read_csv(SRC / "monthly_totals.csv")
x = pd.to_datetime(m.month + "-01")
fig, ax = plt.subplots(figsize=(8, 4.5))
ax.plot(x, m.trips, color="black", label="All retained trips")
ax.plot(
    x,
    m.station_like_trips,
    color="0.5",
    ls="--",
    label="Both endpoints have station-like codes",
)
ax.axvline(
    pd.Timestamp("2023-01-19"),
    color="0.35",
    ls=":",
    lw=1,
    label="Price change on 19 January 2023",
)
ax.set(title="Figure 1. Monthly MOL Bubi trips, 2022–2024", ylabel="Number of trips")
ax.yaxis.set_major_formatter(FuncFormatter(lambda v, p: f"{int(v):,}"))
date_axis(ax)
ax.legend(fontsize=8, loc="upper left")
save(
    fig,
    ax,
    "Figure_1_Monthly_trips.png",
    "Source: BKK rental sheets, January 2022–December 2024. Provisional counts.\nStation-like endpoints are a label-based proxy, not a fixed-station sample.",
)
mix = pd.read_csv(SRC / "monthly_pass_mix.csv")
p = mix.pivot(index="month", columns="display_group", values="share").fillna(0)
fig, ax = plt.subplots(figsize=(8, 4.5))
for g, c, l in [
    ("Monthly pass", "black", "-"),
    ("Annual pass", "black", "--"),
    ("PAYG", "0.4", "-."),
    ("Other products or missing", "0.6", ":"),
]:
    ax.plot(pd.to_datetime(p.index + "-01"), p[g], color=c, ls=l, label=g)
ax.axvline(pd.Timestamp("2023-01-19"), color="0.65", ls=":", lw=0.7)
ax.set(
    title="Figure 2. Monthly trip shares by product group, 2022–2024",
    ylabel="Share of retained trips",
    ylim=(0, 1),
)
ax.yaxis.set_major_formatter(PercentFormatter(1))
date_axis(ax)
ax.legend(fontsize=8, loc="upper right")
save(
    fig,
    ax,
    "Figure_2_Pass_shares.png",
    "Source: BKK rental sheets, January 2022–December 2024. Case variants combined.\nCoupons remain separate from passes. The vertical line marks 19 January 2023.",
)
fig, ax = plt.subplots(figsize=(8, 4.5))
for y, l, c in [("2022", ":", "0.5"), ("2023", "--", "black"), ("2024", "-", "black")]:
    z = m[m.month.str.startswith(y)]
    ax.plot(z.month.str[5:].astype(int), z.trips, ls=l, color=c, label=y)
ax.set(
    title="Figure 3. Monthly ridership compared across years",
    ylabel="Number of trips",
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
ax.yaxis.set_major_formatter(FuncFormatter(lambda v, p: f"{int(v):,}"))
ax.legend(fontsize=9)
save(
    fig,
    ax,
    "Figure_3_Seasonal_comparison.png",
    "Source: BKK rental sheets, January 2022–December 2024. Same-month comparisons\nare descriptive and do not adjust for weather or network changes.",
)
n = pd.read_csv(SRC / "observed_origin_codes.csv")
fig, ax = plt.subplots(figsize=(8, 4.5))
ax.plot(pd.to_datetime(n.month + "-01"), n.distinct_station_like_codes, color="black")
ax.set(
    title="Figure 4. Observed station-like origin codes, 2022–2024",
    ylabel="Number of distinct observed origin codes",
)
date_axis(ax)
save(
    fig,
    ax,
    "Figure_4_Network_context.png",
    "Source: origin labels in BKK rental sheets, January 2022–December 2024.\nObserved codes are not official operating-station counts or verified opening dates.",
)
