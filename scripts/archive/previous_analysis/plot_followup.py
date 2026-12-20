from pathlib import Path
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

O = Path(__file__).resolve().parents[3] / "output/professor_followup"
plt.rcParams.update(
    {"font.size": 10, "axes.spines.top": False, "axes.spines.right": False}
)
a = pd.read_csv(O / "annual_ticket_counts.csv")
a["share"] = 100 * a.trips / a.groupby(["scenario", "year"]).trips.transform("sum")
f, ax = plt.subplots(figsize=(7, 4))
for scenario, g in a[a.group == "annual"].groupby("scenario"):
    ax.plot(
        g.year,
        g.share,
        "o--" if scenario == "baseline" else "o-",
        color="gray" if scenario == "baseline" else "black",
        label="Original baseline" if scenario == "baseline" else "Trips ≥60 seconds",
    )
ax.set(
    xticks=[2022, 2023, 2024],
    ylabel="Annual-pass trips / all trips (%)",
    title="Annual-pass share: duration sensitivity",
)
ax.legend()
f.tight_layout()
f.savefig(O / "figure_1_duration_sensitivity.png", dpi=180)
plt.close(f)
t = pd.read_csv(O / "switching_monthly.csv")
t = t[t.scenario == "at_least_60_seconds"]
f, ax = plt.subplots(figsize=(10, 4))
for direction, g in t.groupby("direction"):
    ax.plot(
        pd.to_datetime(g.month),
        g.transition_events,
        label="Monthly → annual"
        if direction == "monthly_to_annual"
        else "Annual → monthly after an earlier forward transition",
        color="black" if direction == "monthly_to_annual" else "gray",
    )
ax.axvline(pd.Timestamp("2023-01-19"), color="gray", linestyle=":")
ax.set(
    ylabel="Observed transition events",
    title="Ticket-use transitions by month (trips ≥60 seconds)",
)
ax.legend(fontsize=8)
f.autofmt_xdate()
f.tight_layout()
f.savefig(O / "figure_2_ticket_transitions.png", dpi=180)
plt.close(f)
s = pd.read_csv(O / "station_share_changes.csv")
s = (
    s[(s.scenario == "at_least_60_seconds") & s.at_least_1000_trips_each_year]
    .nlargest(10, "change_2022_2024_pp")
    .sort_values("change_2022_2024_pp")
)
f, ax = plt.subplots(figsize=(10, 5))
ax.barh(s["Name of the docking station"], s.change_2022_2024_pp, color="gray")
ax.set(
    xlabel="Change in annual-pass share, 2022–2024 (percentage points)",
    title="Largest increases among origins with ≥1,000 trips in both years",
)
f.tight_layout()
f.savefig(O / "figure_3_station_share_changes.png", dpi=180)
plt.close(f)
