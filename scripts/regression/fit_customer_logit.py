"""One observation per account, pre-change predictors only; explicit cohort sensitivities."""

from pathlib import Path
import json, warnings
import numpy as np
import pandas as pd
import statsmodels.api as sm
from sklearn.model_selection import train_test_split
from sklearn.metrics import roc_auc_score, brier_score_loss, log_loss

R = Path(__file__).resolve().parents[2]
O = R / "output/final_analysis"
P = R / "data/processed_private"
u = pd.read_csv(P / "customer_model_inputs.csv.gz")
rows = []
flow = []
models = {}


def design(d):
    c = pd.get_dummies(
        d.first_cohort.astype(str), prefix="first_seen", drop_first=True, dtype=float
    )
    x = pd.DataFrame(
        {
            "log2_1plus_trips_per_month": np.log2(1 + d.trips_per_month),
            "log2_1plus_mean_duration_min": np.log2(1 + d.mean_duration_min),
            "weekend_per_10pp": d.weekend_share * 10,
            "morning_per_10pp": d.morning_share * 10,
            "afternoon_per_10pp": d.afternoon_share * 10,
        },
        index=d.index,
    )
    return sm.add_constant(pd.concat([x, c], axis=1)).astype(float)


for window, require_monthly, min_days, name in [
    ("one_year", False, 0, "primary_one_year"),
    ("through_2024", False, 0, "long_followup"),
    ("one_year", True, 0, "monthly_before_and_after"),
    ("one_year", False, 30, "at_least_30_days_history"),
]:
    z = u[u.window.eq(window)].copy()
    eligible = z.eligible.astype(bool) & (z.exposure_months * 30.4375 >= min_days)
    if require_monthly:
        eligible &= z.post_monthly > 0
    d = z[eligible].copy()
    x = design(d)
    y = d.switched
    assert x.notna().all().all() and np.isfinite(x).all().all() and y.nunique() == 2
    assert np.linalg.matrix_rank(x) == x.shape[1] # methodology part - logictic regression
    fit = sm.Logit(y, x).fit(disp=False, maxiter=150, cov_type="HC0") # here
    assert fit.mle_retvals["converged"], name
    assert np.isfinite(fit.params).all() and np.isfinite(fit.bse).all()
    ci = fit.conf_int()
    res = pd.DataFrame(
        {
            "term": fit.params.index,
            "coefficient": fit.params.values,
            "robust_se": fit.bse.values,
            "odds_ratio": np.exp(fit.params.values),
            "ci95_low": np.exp(ci[0].values),
            "ci95_high": np.exp(ci[1].values),
            "p_value": fit.pvalues.values,
        }
    )
    res["model"] = name
    rows.append(res)
    flow.append(
        {
            "model": name,
            "customers": len(d),
            "switchers": int(y.sum()),
            "nonswitchers": int((1 - y).sum()),
            "switching_rate": float(y.mean()),
            "eligible_pre_monthly_no_pre_annual": int(
                ((z.pre_monthly_recent > 0) & (z.pre_annual == 0)).sum()
            ),
            "excluded_no_post_monthly_or_annual": int(
                (
                    (z.pre_monthly_recent > 0)
                    & (z.pre_annual == 0)
                    & ((z.post_monthly + z.post_annual) == 0)
                ).sum()
            ),
            "converged": bool(fit.mle_retvals["converged"]),
            "parameters": len(fit.params),
            "design_condition_number": float(np.linalg.cond(x)),
            "pseudo_r_squared": float(fit.prsquared),
            "log_likelihood": float(fit.llf),
        }
    )
    if name == "primary_one_year":
        train, test = train_test_split(
            np.arange(len(d)), test_size=0.2, random_state=20261220, stratify=y
        )
        trainfit = sm.Logit(y.iloc[train], x.iloc[train]).fit(disp=False, maxiter=150)
        assert trainfit.mle_retvals["converged"]
        pred = trainfit.predict(x.iloc[test]) # here too. 
        null = np.repeat(y.iloc[train].mean(), len(test)) # here
        metrics = {
            "split": "80/20 customer split, stratified, seed 20261220",
            "train_customers": len(train),
            "test_customers": len(test),
            "test_auc": float(roc_auc_score(y.iloc[test], pred)),
            "test_brier": float(brier_score_loss(y.iloc[test], pred)),
            "null_test_brier": float(brier_score_loss(y.iloc[test], null)),
            "test_log_loss": float(log_loss(y.iloc[test], pred)),
            "null_test_log_loss": float(log_loss(y.iloc[test], null)),
        }
        cal = pd.DataFrame(
            {"prediction": pred.to_numpy(), "observed": y.iloc[test].to_numpy()}
        )
        cal["decile"] = pd.qcut(cal.prediction, 10, duplicates="drop")
        cal.groupby("decile", observed=True).agg(
            customers=("observed", "size"),
            mean_prediction=("prediction", "mean"),
            observed_rate=("observed", "mean"),
        ).to_csv(O / "logit_test_calibration.csv")
        # Probability contrast averages over the eligible cohort's observed other characteristics.
        contrasts = []
        for freq in [2, 10, 30]:
            xx = x.copy()
            xx["log2_1plus_trips_per_month"] = np.log2(1 + freq)
            contrasts.append(
                {
                    "trips_per_month": freq,
                    "average_predicted_probability": float(fit.predict(xx).mean()),
                }
            )
        pd.DataFrame(contrasts).to_csv(
            O / "logit_frequency_probability_contrasts.csv", index=False
        )
        (O / "logit_primary_summary.txt").write_text(fit.summary().as_text())
        (O / "logit_test_metrics.json").write_text(json.dumps(metrics, indent=2))
        print(json.dumps(metrics), flush=True)
    print(name, len(d), int(y.sum()), flush=True)
pd.concat(rows).to_csv(O / "customer_logit_coefficients.csv", index=False)
pd.DataFrame(flow).to_csv(O / "customer_logit_cohorts.csv", index=False)
# Metadata documents all choices not explicitly settled by the supervisor.
(O / "regression_specification.json").write_text(
    json.dumps(
        {
            "status": "provisional association model; cohort/window choices require supervisor review",
            "estimator": "unpenalized maximum-likelihood logistic regression; HC0 sandwich standard errors",
            "history": "cleaned May 2021–18 January 2023 records; first observed is not verified registration",
            "primary_cohort": "monthly use during 19 Jan 2022–18 Jan 2023; no observed annual use before 19 Jan 2023; monthly or annual use observed during next 365 days",
            "primary_outcome": "at least one annual-pass/coupon trip from 19 Jan 2023 through 18 Jan 2024",
            "comparison_outcome_zero": "post-change monthly use and no annual use in that window",
            "predictors": "first-observed month/year fixed effects, log2(1+trips/month), log2(1+mean duration minutes), weekend/morning/afternoon shares per 10pp; all measured before change",
            "exposure": "days from first cleaned observed trip to 19 Jan 2023 divided by 30.4375; includes zero-trip exposure days",
            "trip_length": "recorded duration in minutes, not distance; a documented interpretation",
            "hours": "07:00<=start<10:00 and 16:00<=start<20:00; source wall times",
            "sensitivities": "post follow-up through Dec 2024; require monthly use after change; require >=30 history days",
            "limitations": "no causal price coefficient; excludes already-annual/anticipatory switchers from primary cohort, inactive users and new post-change entrants; binary outcome does not prove sustained adoption; surviving-user selection and unidentified account continuity",
        },
        indent=2,
    )
)
