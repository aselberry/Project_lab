"""Validate source-backed sample counts and reconciliation of the full outputs."""

from pathlib import Path
import json
import pandas as pd

root = Path(__file__).resolve().parents[2]
out = root / "output"
daily = pd.read_csv(out / "daily_trips_by_pass.csv")
totals = pd.read_csv(out / "daily_trips.csv")
monthly = pd.read_csv(out / "monthly_trips_by_pass.csv")
mt = pd.read_csv(out / "monthly_totals.csv")
coverage = pd.read_csv(out / "file_coverage.csv")
assert (
    daily.trips.sum()
    == totals.trips.sum()
    == monthly.trips.sum()
    == mt.trips.sum()
    == coverage.included_rows.sum()
)
assert not daily.duplicated(["date", "pass_type"]).any()
assert daily.date.max() <= "2025-12-24"
assert (daily.trips > 0).all() and (daily.station_like_trips <= daily.trips).all()
assert ((monthly.groupby("month").share.sum() - 1).abs() < 1e-12).all()
assert coverage.raw_rows.sum() >= daily.trips.sum()
for name in ["2021_12", "2025_12"]:
    raw = pd.read_excel(
        root / "data/raw" / f"{name}.xlsx", engine="calamine", sheet_name=0
    )
    start = raw["Start time"] if "Start time" in raw else raw.start_time
    end = raw["End time"] if "End time" in raw else raw.end_time
    cat = raw["Termek"] if "Termek" in raw else raw.coupon_name
    # Independent sample aggregation; raw samples have no duplicates.
    valid = (
        start.notna()
        & end.notna()
        & (end > start)
        & (start.dt.normalize() <= pd.Timestamp("2025-12-24"))
    )
    expected = (
        pd.DataFrame(
            {
                "date": start[valid].dt.strftime("%Y-%m-%d"),
                "pass_type": cat[valid].fillna("__MISSING__"),
            }
        )
        .value_counts()
        .rename("trips")
        .sort_index()
    )
    actual = (
        daily[daily.date.str.startswith(name.replace("_", "-"))]
        .set_index(["date", "pass_type"])
        .trips.sort_index()
    )
    pd.testing.assert_series_equal(expected, actual, check_dtype=False)
print(
    json.dumps(
        {
            "status": "PASS",
            "checks": [
                "daily/monthly/source reconciliation",
                "unique daily category keys",
                "cutoff respected",
                "station sensitivity bounds",
                "monthly shares sum to one",
                "independent December 2021 and December 2025 source aggregations",
            ],
        },
        indent=2,
    )
)
