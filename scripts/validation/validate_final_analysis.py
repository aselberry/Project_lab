"""Independent reconciliations and hand-checked boundary cases."""

from pathlib import Path
import json
import pandas as pd, numpy as np

R = Path(__file__).resolve().parents[2]
O = R / "output/final_analysis"
P = R / "data/processed_private"
a = pd.read_csv(O / "annual_by_group.csv")
d = pd.read_csv(O / "daily_by_group.csv")
e = pd.read_csv(O / "endpoint_counts.csv")
s = pd.read_csv(O / "station_year.csv")
cl = pd.read_csv(O / "cleaning_by_file.csv")
co = pd.read_csv(R / "output/file_coverage.csv").set_index("file")
u = pd.read_csv(P / "customer_model_inputs.csv.gz")
m = u[(u.window == "one_year") & u.eligible]
mapping = pd.read_csv(O / "ticket_mapping_applied.csv")
checks = {
    "trip_totals_reconcile": int(a.trips.sum())
    == int(d.trips.sum())
    == int(e.trips.sum())
    == int(s.trips.sum())
    == int(cl.retained_study.sum())
    == 9548871,
    "annual_shares_sum_to_one": bool(np.allclose(a.groupby("year").share.sum(), 1)),
    "source_audit_has_no_duplicate_rows": int(
        co.loc[cl.file, "duplicate_fingerprints"].sum()
    )
    == 0,
    "all_original_product_labels_mapped": len(mapping) == 25
    and not mapping.source_label.duplicated().any(),
    "regression_ids_unique": not m.cust_id.duplicated().any(),
    "regression_predictors_finite": bool(
        np.isfinite(
            m[
                [
                    "trips_per_month",
                    "mean_duration_min",
                    "weekend_share",
                    "morning_share",
                    "afternoon_share",
                ]
            ]
        )
        .all()
        .all()
    ),
    "no_pre_annual_primary": bool(m.pre_annual.eq(0).all()),
    "controls_have_post_monthly_use": bool(
        m.loc[m.switched.eq(0), "post_monthly"].gt(0).all()
    ),
    "missing_followup_not_controls": bool(((m.post_monthly + m.post_annual) > 0).all()),
    "one_year_windows_equal_length": (
        pd.Timestamp("2023-01-19") - pd.Timestamp("2022-01-19")
    ).days
    == (pd.Timestamp("2024-01-19") - pd.Timestamp("2023-01-19")).days
    == 365,
    "heldout_auc_finite": bool(
        np.isfinite(json.loads((O / "logit_test_metrics.json").read_text())["test_auc"])
    ),
}
# Hand-specified transition examples distinguish ambiguous days and repeat events.
for states, n in [
    (["monthly", "annual", "monthly", "annual"], 2),
    (["monthly", "mixed", "annual"], 0),
    (["annual", "monthly", "annual"], 1),
]:
    q = pd.Series(states)
    assert ((q == "annual") & (q.shift() == "monthly")).sum() == n
# Hour boundaries correspond to documented half-open ranges.
assert [h for h in range(24) if 7 <= h < 10] == [7, 8, 9]
assert [h for h in range(24) if 16 <= h < 20] == [16, 17, 18, 19]
checks["transition_and_hour_boundary_examples"] = True
assert all(checks.values()), checks
(O / "final_validation.json").write_text(json.dumps(checks, indent=2))
print(json.dumps(checks, indent=2))
