"""Prepare scoped native document edits from the verified original snapshot and results."""

from pathlib import Path
import json
import pandas as pd

R = Path(__file__).resolve().parents[2]
O = R / "output/final_analysis"
d = json.loads((R / "tmp/final_doc_before.json").read_text())
ps = [p for p in d["tabs"][0]["body"]["content"] if "paragraph" in p]


def text(p):
    return "".join(
        e.get("textRun", {}).get("content", "") for e in p["paragraph"]["elements"]
    )


def find(prefix):
    a = [p for p in ps if text(p).startswith(prefix)]
    assert len(a) == 1, (prefix, len(a))
    return a[0]


s = json.loads((O / "summary.json").read_text())
a = pd.read_csv(O / "annual_by_group.csv")
tot = a.groupby("year").trips.sum()
annual = a[a.group == "Annual pass"].set_index("year")
monthly = a[a.group == "Monthly pass"].set_index("year")
ep = pd.read_csv(O / "endpoint_counts.csv")
bike = int(
    ep.loc[ep.origin_kind.eq("BIKE") | ep.destination_kind.eq("BIKE"), "trips"].sum()
)
both = int(
    ep.loc[ep.origin_kind.eq("BIKE") & ep.destination_kind.eq("BIKE"), "trips"].sum()
)
co = pd.read_csv(O / "monthly_origin_codes.csv")
reg = pd.read_csv(O / "customer_logit_cohorts.csv").set_index("model")
coef = pd.read_csv(O / "customer_logit_coefficients.csv")
main = coef[coef.model == "primary_one_year"].set_index("term")
metrics = json.loads((O / "logit_test_metrics.json").read_text())
st = pd.read_csv(O / "station_year_changes.csv")
rank = st[(st.trips_2022 >= 1000) & (st.trips_2024 >= 1000)].nlargest(3, "change_pp")
freq = main.loc["log2_1plus_trips_per_month"]
morn = main.loc["morning_per_10pp"]
r = reg.loc["primary_one_year"]
ops = []


def replace(prefix, new):
    p = find(prefix)
    ops.append({"start": p["startIndex"], "end": p["endIndex"] - 1, "text": new})


replace(
    "We examined how MOL Bubi",
    "On 19 January 2023, the monthly MOL Bubi pass price increased from HUF 500 to HUF 1,000 (+100%), while the annual price rose from HUF 5,000 to HUF 8,500 (+70%). Annual passes therefore became cheaper relative to repeated monthly purchases. We examine whether the shift toward annual-pass use persisted through 2024 and which previous travel habits were associated with later switching. Simultaneous changes in stations and bicycle availability prevent these comparisons from isolating a pure causal price effect.",
)
replace(
    "The updated analysis covers",
    f"The analysis covers 1 January 2022–31 December 2024 using 36 monthly rental files. We retain trips lasting at least 60 seconds, including exactly 60 seconds, and exclude invalid timing records. We removed 325 additional trips with unrecognised operational endpoints and 1,018 trips involving workshop, delivery or storage codes in the 9xxx range. The final dataset contains {s['retained_trips']:,} trips. Annual and monthly groups now include the corresponding coupons according to the supplied ticket classification. Original files remain unchanged.",
)
replace(
    "1. Total ridership increased",
    "1. Ridership increased and shows strong seasonality",
)
for year in [2022, 2023, 2024]:
    replace(
        str(year) + ":",
        f"{year}: {tot[year]:,} trips."
        + (
            f" An increase of {100 * (tot[year] / tot[year - 1] - 1):.1f}%."
            if year > 2022
            else ""
        ),
    )
replace("11.14%", f"{100 * annual.loc[2022, 'share']:.2f}% of trips in 2022.")
replace("25.68%", f"{100 * annual.loc[2023, 'share']:.2f}% in 2023.")
replace("23.52%", f"{100 * annual.loc[2024, 'share']:.2f}% in 2024.")
replace(
    "The corresponding annual-pass trip counts",
    "The corresponding annual-pass/coupon trip counts were "
    + ", ".join(f"{annual.loc[y, 'trips']:,}" for y in [2022, 2023])
    + f" and {annual.loc[2024, 'trips']:,}.",
)
replace(
    "Monthly-pass share moved",
    f"Monthly-pass/coupon share fell from {100 * monthly.loc[2022, 'share']:.2f}% in 2022 to {100 * monthly.loc[2023, 'share']:.2f}% in 2023, then partly recovered to {100 * monthly.loc[2024, 'share']:.2f}% in 2024.",
)
replace(
    "These percentages describe",
    "These percentages describe trips, rather than purchases or numbers of customers. Their denominator includes all retained trips, including PAYG and other products. Annual coupons are grouped with annual passes and monthly coupons with monthly passes, following the supplied classification. Other products retain their specified groups; missing labels remain Other. All 25 original labels were matched to that mapping. Customer-level changes in recorded ticket use are examined in Section 4.",
)
replace(
    "Figure 2:", "Figure 3: Monthly trip shares by ticket group, including coupons."
)
replace(
    "4. Network changes", "3. Network changes complicate the interpretation of growth"
)
replace(
    "The number of distinct station-like",
    f"The number of distinct observed public station-code origins increased from {co.iloc[0].observed_origin_codes} in January 2022 to {co.iloc[-1].observed_origin_codes} in December 2024. Workshop and other 9xxx operational codes are excluded from this measure.",
)
replace(
    "These are codes observed",
    f"These are observed codes, not verified counts of operating stations. Usage, temporary closures and openings can affect the count. BIKE labels denote endpoints outside a docking station: {bike:,} retained trips have a BIKE-labelled start, return or both. Of these, {both:,} have BIKE labels at both ends, explaining how a single trip can have two such endpoints. BIKE trips remain included in total ridership.",
)
replace("5. Customers changed", "4. Customers changed the ticket types used for trips")
replace(
    "Among trips lasting",
    f"The final 2022–2024 dataset contains {s['pass_coupon_customer_ids']:,} distinct customer IDs with at least one pass or coupon trip, excluding PAYG and missing product labels. Of these, {s['forward_customer_ids']:,} show a monthly-to-annual ticket-use transition. For {s['first_forward_before_change']:,}, the first observed transition occurs before 19 January 2023; for {s['first_forward_on_after_change']:,}, it occurs on or after that date. These counts use the revised ticket grouping and replace the earlier switching counts.",
)
replace(
    "Of these 6,528",
    f"Among the {s['forward_customer_ids']:,} switching IDs, {s['switchback_customer_ids']:,} ({100 * s['switchback_customer_ids'] / s['forward_customer_ids']:.1f}%) later return from annual to monthly use. There are {s['forward_events']:,} forward transition events because the same ID can change ticket groups repeatedly. For example, monthly use followed by annual, then monthly, then annual use contributes two forward events but only one switching customer.",
)
replace(
    "A transition is",
    f"For the descriptive switching count, we order each ID’s calendar days of monthly/annual use. A monthly-only day followed by the next observed monthly/annual-use day being annual-only is counted as a forward transition. A day using both groups is recorded separately rather than assigned an arbitrary order. There are {s['mixed_customer_days']:,} such customer-days across {s['mixed_customer_ids']:,} IDs. Only {s['mixed_days_within_14_days']:,} days ({100 * s['mixed_days_within_14_days'] / s['mixed_customer_days']:.1f}%) fall between 5 January and 2 February 2023, the ±14-day window around the price change. Mixed use therefore is not confined to that window. Overlapping entitlements are possible, but purchase and expiry dates are unavailable. Other-product-only days are skipped, so transitions can span gaps. These are ticket-use changes, not verified purchases or motives.",
)
replace("6. Annual-pass growth", "5. Annual-pass growth varied across origin stations")
ranktext = "; ".join(
    f"{str(x.label).split('-', 1)[-1].strip()} ({100 * x.annual_share_2022:.2f}% to {100 * x.annual_share_2024:.2f}%, +{x.change_pp:.2f} percentage points)"
    for _, x in rank.iterrows()
)
replace(
    "Annual-pass shares were calculated",
    "Annual-pass/coupon shares were calculated by origin code and calendar year, using all retained departures from the origin as the denominator, irrespective of destination type. Among origins with at least 1,000 trips in both 2022 and 2024, the three largest increases were "
    + ranktext
    + ".",
)
replace(
    "After excluding trips shorter",
    "The cleaned and reclassified data show increased recorded ridership and a sustained rise in annual-pass/coupon trip share between 2022 and 2024, with a decline in that share from 2023 to 2024. Customer switching and station maps describe who changed recorded ticket use and where annual-pass growth was concentrated. The customer regression finds associations between previous travel habits and later annual use.",
)
replace(
    "The main patterns remain similar",
    "These results do not isolate the causal effect of pricing. The customer model has modest predictive ability and uses a selected cohort of previously monthly users who remain observable afterwards. It does not represent inactive customers, new entrants or customers who had already used annual products before the increase. Seasonality, weather, network expansion and bicycle availability have not been causally separated.",
)
replace(
    "Daily trip counts by ticket group",
    "Cleaning, the supplied ticket classification, refreshed descriptive results, two station maps and a provisional customer logistic regression are complete. Remaining decisions and next steps are:",
)
replace(
    "Confirming product classifications",
    "Confirm the proposed regression cohort, one-year follow-up and interpretation of trip length as duration with the supervisor.",
)
replace(
    "Resolving unmatched station codes",
    "Review the documented exclusion of 9xxx operational locations and any remaining unmatched public station codes.",
)
replace(
    "Reviewing the ticket-use switching definitions",
    "Review whether annual use on one day is sufficient to define switching, and whether mixed-use days require a different treatment.",
)
replace(
    "Incorporating calendar variables",
    "Consider alternative seasonality, exposure and weather controls if further models are required; these have not been added as causal adjustments here.",
)
replace(
    "Discussing an appropriate station-level",
    "Decide whether to add the separately proposed station regression using district, rail connection, previous departures and previous trip duration.",
)
# Move matching-month comparison into Section 1; remove the now-redundant Section 3.
start = find("3. Ridership shows")["startIndex"]
end = find("4. Network changes")["startIndex"]
ops.append({"start": start, "end": end, "text": ""})
season = "The matching-calendar-month comparison shows that riding is substantially higher in warmer months. This means that winter-to-spring growth around January cannot by itself establish a pricing response. Matching months across years is a useful descriptive comparison, but weather, station availability and other conditions can still differ.\nFigure 2: Monthly ridership compared across years.\n[FIGURE_2]\n"
ops.append(
    {
        "start": find("2. The annual-pass")["startIndex"],
        "end": find("2. The annual-pass")["startIndex"],
        "text": season,
    }
)
extra = f"""6. Maps show where the before-and-after changes occurred
The maps compare 19 January 2022–18 January 2023 with 19 January 2023–18 January 2024, two 365-day windows containing a full seasonal cycle. These windows are explicit working assumptions for supervisor review. The first map shows percentage-point changes in annual-pass/coupon trip share. The second shows changes in average daily departures, calculated as trips divided by 365 calendar days. Temporary closures cannot be removed from those denominators without operation histories.
Each coloured point represents an origin station. Blue denotes the minimum observed change and red the maximum, so the colour midpoint need not equal zero. There are {s["mapped_comparable_stations"]:,} located origins with calculable shares in both windows. New or unpaired stations appear as unfilled circles; missing before-period values are not interpreted as zero shares. Their trips remain included in network totals. This is a descriptive spatial comparison: expansion may also influence the existing stations. Coordinates are medians of valid recorded station coordinates.
Figure 7: Change in annual-pass/coupon share by origin station.
[FIGURE_7]
Figure 8: Change in daily departures by origin station.
[FIGURE_8]
7. Customer logistic regression
The provisional primary sample contains {int(r.customers):,} customer IDs that used monthly products during the year before 19 January 2023, had no observed annual-product use before that date, and used a monthly or annual product during the next year. Of these, {int(r.switchers):,} ({100 * r.switching_rate:.2f}%) used an annual product in that follow-up year. These are a narrower group than the descriptive switching population above. Of {int(r.eligible_pre_monthly_no_pre_annual):,} otherwise eligible pre-change IDs, {int(r.excluded_no_post_monthly_or_annual):,} lack monthly/annual use in the follow-up and are excluded rather than labelled non-switchers. The model outcome is 1 for any annual use and 0 for continued monthly use without annual use.
All predictors are measured before the price increase: trips per month, average recorded duration, weekend share, morning share (07:00–09:59), afternoon share (16:00–19:59), and first-observed month/year indicators. Available May 2021–18 January 2023 records provide historical predictors only; descriptive outcomes remain in 2022–2024. First observed use is not verified registration. Trips per month divide pre-change trips by exposure time since first observed use, including days with no trips. Frequency and duration enter as log2(1 + value) to reduce extreme-value influence. Trip length is interpreted here as duration rather than distance.
In the primary model, doubling (1 + trips per month) is associated with an adjusted odds ratio of {freq.odds_ratio:.2f} (robust 95% confidence interval {freq.ci95_low:.2f}–{freq.ci95_high:.2f}). A 10-percentage-point increase in morning-peak share is associated with an odds ratio of {morn.odds_ratio:.2f} ({morn.ci95_low:.2f}–{morn.ci95_high:.2f}). These indicate higher odds of later annual use after accounting for the other included characteristics; odds are not probabilities and these are not causal price effects. Average model-predicted switching probabilities are approximately 12.0% at two trips/month and 16.0% at ten trips/month, holding each customer’s other recorded characteristics fixed and averaging over the sample.
All four specifications converged. The principal associations with frequency and morning use remain positive when follow-up extends through December 2024, when monthly use is also required afterwards, and when at least 30 days of prior history is required. However, the monthly-before-and-after requirement changes the sample substantially: {int(reg.loc["monthly_before_and_after", "switchers"]):,} of {int(reg.loc["monthly_before_and_after", "customers"]):,} IDs then switch, compared with {int(r.switchers):,} of {int(r.customers):,} in the primary cohort. The cohort choice therefore needs explicit agreement.
A fixed 80/20 split by customer gives held-out AUC {metrics["test_auc"]:.3f}. The Brier score is {metrics["test_brier"]:.3f}, compared with {metrics["null_test_brier"]:.3f} for a constant-probability prediction. This is modest discrimination. The full model uses maximum likelihood with HC0 robust standard errors. Account continuity, unobserved purchases, customer attrition, anticipation before 19 January and the provisional sample definition limit interpretation.
Figure 9: Customer logistic regression odds ratios and robust confidence intervals.
[FIGURE_9]
"""
ops.append(
    {
        "start": find("Overall interpretation")["startIndex"],
        "end": find("Overall interpretation")["startIndex"],
        "text": extra,
    }
)
# Pricing provenance and method source in the document itself, with hyperlinks applied after readback.
last = ps[-1]["endIndex"] - 1
ops.append(
    {
        "start": last,
        "end": last,
        "text": "\nSources and reproducibility\nPricing context: BKK’s 2021 relaunch notice and its December 2022 announcement of the 19 January 2023 fees. Ticket grouping and operational exclusions follow supervisor correspondence of 20 and 24 November 2026. Station-opening metadata and rail-connection data were supplied by the supervisor. Customer models use statsmodels logistic regression; maps use recorded coordinates and an Esri street basemap. Source file checksums, cleaning counts, model specifications, coefficients, diagnostics, map values and scripts are retained with the analysis. No customer identifiers are included in shared result files.\n",
    }
)
ops.sort(key=lambda x: x["start"], reverse=True)
(O / "document_edits.json").write_text(
    json.dumps(
        {"revision": d["revisionId"], "tab": "t.0", "operations": ops},
        ensure_ascii=False,
    )
)
print("Prepared", len(ops), "scoped text/move operations")
