"""Publication-style figures and two station point heat maps on Budapest basemap."""

from pathlib import Path
import pandas as pd, numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import Normalize
from matplotlib.ticker import StrMethodFormatter
import rasterio, folium
from folium import plugins
from branca.colormap import LinearColormap

R = Path(__file__).resolve().parents[2]
O = R / "output/final_analysis"
plt.rcParams.update(
    {"font.size": 10, "axes.spines.top": False, "axes.spines.right": False}
)
m = pd.read_csv(O / "monthly_by_group.csv")
t = m.groupby("month")[["trips", "station_like_trips"]].sum()
dates = pd.to_datetime(t.index)
note = "Source: original MOL Bubi rental records. Duration ≥60 seconds; operational endpoints removed.\nTicket groups follow supervisor classification. Descriptive results, not causal price effects."


def save(fig, n, extra=""):
    fig.text(0.02, 0.015, note + ("\n" + extra if extra else ""), fontsize=8)
    fig.tight_layout(rect=(0, 0.12, 1, 1))
    fig.savefig(O / f"figure_{n}.png", dpi=180)
    plt.close(fig)


fig, ax = plt.subplots(figsize=(10, 5.6))
ax.plot(dates, t.trips, color="black", label="All retained trips")
ax.plot(
    dates,
    t.station_like_trips,
    "--",
    color="gray",
    label="Both endpoints have public station-code formats",
)
ax.axvline(pd.Timestamp("2023-01-19"), ls=":", color="gray")
ax.set(title="Monthly ridership, 2022–2024", ylabel="Trips", xlabel="Month")
ax.yaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))
ax.legend(fontsize=8)
save(fig, 1)
fig, ax = plt.subplots(figsize=(10, 5.6))
tt = t.reset_index()
tt["year"] = tt.month.str[:4]
tt["n"] = tt.month.str[5:].astype(int)
for y, ls, c in [
    ("2022", ":", "gray"),
    ("2023", "--", "black"),
    ("2024", "-", "black"),
]:
    z = tt[tt.year == y]
    ax.plot(z.n, z.trips, ls=ls, color=c, label=y)
ax.set(
    title="Ridership by calendar month and year",
    xlabel="Calendar month",
    ylabel="Trips",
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
ax.yaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))
ax.legend()
save(
    fig,
    2,
    "Matching months show seasonality but do not adjust statistically for weather or network changes.",
)
fig, ax = plt.subplots(figsize=(10, 5.6))
for g, ls, c in [
    ("Monthly pass", "-", "black"),
    ("Annual pass", "--", "black"),
    ("PAYG", "-.", "gray"),
    ("Other", ":", "gray"),
]:
    z = m[m.group == g]
    ax.plot(pd.to_datetime(z.month), 100 * z.share, ls=ls, color=c, label=g)
ax.axvline(pd.Timestamp("2023-01-19"), ls=":", color="lightgray")
ax.set(
    title="Monthly ticket-group shares",
    xlabel="Month",
    ylabel="Share of all retained trips (%)",
    ylim=(0, 100),
)
ax.legend(fontsize=8)
save(fig, 3, "Annual and monthly groups include the corresponding coupons.")
c = pd.read_csv(O / "monthly_origin_codes.csv")
fig, ax = plt.subplots(figsize=(10, 5.6))
ax.plot(pd.to_datetime(c.month), c.observed_origin_codes, color="black")
ax.set(
    title="Observed public station-code origins",
    xlabel="Month",
    ylabel="Distinct observed origin codes",
)
save(
    fig,
    4,
    "Observed station codes do not establish opening dates or temporary closures.",
)
f = pd.read_csv(O / "monthly_to_annual_monthly.csv")
b = pd.read_csv(O / "annual_to_monthly_after_forward_monthly.csv")
fig, ax = plt.subplots(figsize=(10, 4.7))
ax.plot(pd.to_datetime(f.month), f.events, color="black", label="Monthly to annual")
ax.plot(
    pd.to_datetime(b.month),
    b.events,
    color="gray",
    label="Annual to monthly after an earlier forward transition",
)
ax.axvline(pd.Timestamp("2023-01-19"), ls=":", color="gray")
ax.set(
    title="Observed ticket-use transitions",
    xlabel="Month of next ticket use",
    ylabel="Transition events",
)
ax.legend(fontsize=8)
save(
    fig,
    5,
    "An account can contribute multiple events. These are ticket-use dates, not purchase dates.",
)
s = pd.read_csv(O / "station_year.csv", dtype={"code": "string"})
p = s.pivot(index="code", columns="year", values=["trips", "annual_share"])
p.columns = [f"{a}_{b}" for a, b in p.columns]
p["change_pp"] = 100 * (p.annual_share_2024 - p.annual_share_2022)
coords = pd.read_csv(O / "station_coordinates.csv", dtype={"code": "string"}).set_index(
    "code"
)
p = p.join(coords)
p.to_csv(O / "station_year_changes.csv")
z = (
    p[(p.trips_2022 >= 1000) & (p.trips_2024 >= 1000)]
    .nlargest(10, "change_pp")
    .sort_values("change_pp")
)
fig, ax = plt.subplots(figsize=(10, 5.6))
ax.barh(
    z.label.str.replace(r"^\d{4}\s*-\s*", "", regex=True), z.change_pp, color="gray"
)
ax.set(
    title="Largest annual-pass share increases, 2022–2024",
    xlabel="Percentage-point increase",
)
save(
    fig,
    6,
    "Ranking requires ≥1,000 trips in each endpoint year. Overall totals retain the expanded network.",
)
v = pd.read_csv(O / "station_map_values.csv", dtype={"code": "string"})
valid = v[v.annual_share_change_pp.notna() & v.lat.notna()].copy()
unpaired = v[v.annual_share_change_pp.isna() & v.lat.notna()].copy()
with rasterio.open(R / "tmp/budapest_basemap.tif") as ds:
    image = ds.read().transpose(1, 2, 0)
    extent = [ds.bounds.left, ds.bounds.right, ds.bounds.bottom, ds.bounds.top]


def merc(lon, lat):
    return np.array(lon) * 20037508.34 / 180, np.log(
        np.tan((90 + np.array(lat)) * np.pi / 360)
    ) / (np.pi / 180) * 20037508.34 / 180


for number, col, label, filename in [
    (
        7,
        "annual_share_change_pp",
        "Change in annual-pass share (percentage points)",
        "map_annual_share.html",
    ),
    (
        8,
        "daily_departures_change",
        "Change in departures per station per day",
        "map_daily_departures.html",
    ),
]:
    lo = float(valid[col].min())
    hi = float(valid[col].max())
    fig, ax = plt.subplots(figsize=(9, 7))
    ax.imshow(image, extent=extent, alpha=0.55)
    x, y = merc(valid.lon, valid.lat)
    scatter = ax.scatter(
        x,
        y,
        c=valid[col],
        cmap="coolwarm",
        norm=Normalize(lo, hi),
        s=35,
        edgecolor="black",
        linewidth=0.25,
    )
    ux, uy = merc(unpaired.lon, unpaired.lat)
    ax.scatter(
        ux,
        uy,
        s=18,
        facecolors="none",
        edgecolors="gray",
        linewidth=0.6,
        label="No before-and-after comparison",
    )
    ax.set_xlim(*merc([18.99, 19.16], [47.44, 47.59])[0])
    ax.set_ylim(*merc([18.99, 19.16], [47.44, 47.59])[1])
    ax.set_axis_off()
    ax.set_title(
        label + "\n19 Jan 2022–18 Jan 2023 versus 19 Jan 2023–18 Jan 2024", fontsize=11
    )
    fig.colorbar(scatter, ax=ax, shrink=0.75, label=label)
    ax.legend(loc="lower left", fontsize=7)
    fig.text(
        0.02,
        0.035,
        "Each dot is an origin station; blue = minimum, red = maximum (zero need not be the midpoint).\nUnpaired stations have no calculable share change. Rates use 365 calendar days, including closure days.\nBasemap: Esri, HERE, Garmin, USGS, Intermap, INCREMENT P, NRCan, Esri Japan, METI,\nEsri China (Hong Kong), Esri Korea, Esri (Thailand), NGCC, © OpenStreetMap contributors, GIS User Community.",
        fontsize=7,
    )
    fig.tight_layout(rect=(0, 0.10, 1, 1))
    fig.savefig(O / f"figure_{number}.png", dpi=180)
    plt.close(fig)
    mp = folium.Map(
        location=[47.50, 19.06],
        zoom_start=12,
        tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}",
        attr="Tiles © Esri; Esri, HERE, Garmin, USGS, Intermap, INCREMENT P, NRCan, Esri Japan, METI, Esri China (Hong Kong), Esri Korea, Esri (Thailand), NGCC, OpenStreetMap contributors, GIS User Community",
    )
    color = LinearColormap(
        ["#233b83", "#f5f5f5", "#9d1420"], vmin=lo, vmax=hi, caption=label
    )
    color.add_to(mp)
    for _, r in valid.iterrows():
        popup = f"{r.label}<br>{label}: {r[col]:.2f}<br>Pre trips: {r.trips_pre:,.0f}; post trips: {r.trips_post:,.0f}"
        folium.CircleMarker(
            [r.lat, r.lon],
            radius=5,
            color="black",
            weight=0.5,
            fill=True,
            fill_color=color(r[col]),
            fill_opacity=0.9,
            popup=popup,
            tooltip=r.label,
        ).add_to(mp)
    for _, r in unpaired.iterrows():
        folium.CircleMarker(
            [r.lat, r.lon],
            radius=4,
            color="gray",
            weight=1,
            fill=False,
            tooltip=str(r.label) + " — no paired-period comparison",
        ).add_to(mp)
    mp.get_root().html.add_child(
        folium.Element(
            '<div style="position:fixed;bottom:25px;left:15px;z-index:9999;background:white;padding:8px;font-size:12px">19 Jan 2022–18 Jan 2023 vs 19 Jan 2023–18 Jan 2024<br>Cleaned trips ≥60 seconds; supervisor ticket groups.<br>Station point heat map; gray circles lack paired data.<br>Interactive map requires an internet connection.</div>'
        )
    )
    mp.save(str(O / filename))
coef = pd.read_csv(O / "customer_logit_coefficients.csv")
co = coef[
    (coef.model == "primary_one_year")
    & ~coef.term.str.startswith("first_seen_")
    & ~coef.term.eq("const")
].copy()
labels = {
    "log2_1plus_trips_per_month": "Doubling (1 + trips per month)",
    "log2_1plus_mean_duration_min": "Doubling (1 + mean duration minutes)",
    "weekend_per_10pp": "Weekend share: +10 percentage points",
    "morning_per_10pp": "Morning-peak share: +10 percentage points",
    "afternoon_per_10pp": "Afternoon-peak share: +10 percentage points",
}
fig, ax = plt.subplots(figsize=(10, 4.8))
y = np.arange(len(co))
ax.errorbar(
    co.odds_ratio,
    y,
    xerr=[co.odds_ratio - co.ci95_low, co.ci95_high - co.odds_ratio],
    fmt="o",
    color="black",
    capsize=3,
)
ax.axvline(1, ls=":", color="gray")
ax.set(
    yticks=y,
    yticklabels=co.term.map(labels),
    xscale="log",
    xlabel="Adjusted odds ratio with robust 95% confidence interval",
    title="Customer switching: logistic regression",
)
ax.xaxis.set_major_formatter(plt.FuncFormatter(lambda x, pos: f"{x:.2f}"))
ax.xaxis.set_minor_formatter(plt.FuncFormatter(lambda x, pos: f"{x:.2f}"))
save(
    fig,
    9,
    "First-observed month/year indicators included. Provisional cohort and one-year follow-up; associations only.",
)
print("Created nine figures and two interactive maps.", flush=True)
