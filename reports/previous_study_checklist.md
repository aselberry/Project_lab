# Previous study: replication checklist for Marija

Source: Ágnes Molnár, *The impact of increased prices on Budapest’s bike-sharing system*, supplied by Berezvai on 28 September 2026. Original PDF is preserved in `materials/`. Reviewed 26 October 2026. This is an assistant-prepared checklist for Marija to review; it does not mark her own review or the joint discussion complete.

## Verified from the paper

- [x] Comparison windows: 8 December 2021–31 March 2022 and 7 December 2022–30 March 2023 (Section II.A, page 2). The price change is 19 January 2023.
- [x] Source: monthly BKK Excel trip records plus a list of 198 stations available at the end of the treatment period (page 1).
- [x] Exclude trips whose start OR end is outside a station; paper reports about 10% per period. Exclude trips involving the 45 stations opened between the periods. The precise station codes are not supplied in the text.
- [x] Drop early December days around removal of the fuel price cap on 6 December 2022; shift comparison dates to align weekdays and weekends. Do not automatically extend this exclusion to all later years.
- [x] Table I reports 394,809 / 585,305 initial rides, 63,869 / 160,509 excluded, and 330,940 / 424,796 useful rides (control / treatment). Its totals combine several exclusions; they are replication targets, not a universal cleaning rule.
- [x] Weather: NASA POWER daily station-coordinate data: temperature at 2 m (°C), corrected precipitation (mm), wind speed at 2 m (m/s), Section II.B.
- [x] Two OLS approaches (Section IV, pages 2–3), with station dummy variables, estimated separately for weekdays/weekends and ticket/monthly/yearly pass trips.
- [x] Difference approach: dependent variable is the difference in rides on matched day types across years; predictors are weather differences, station indicators and a post-change `Period` indicator.
- [x] Level approach: dependent variable is ride counts; predictors are weather, station indicators, treatment-year `Period`, within-season before/after-19-January `Period_t`, and `t_dependence` for actual price exposure. A conventional DID representation is `rides ~ treatment_year + post_Jan19 + treatment_year:post_Jan19 + weather + station`. This formula is an interpretation of the prose, not recovered executable code.
- [x] Temperature is transformed because demand is nonlinear. Figure 4 shows several scaled-temperature difference indicators; Figure 5 lists an `Hourly_temperature_(C°)__scaled` regressor. Exact scaling/bin boundaries and encoding are not documented sufficiently to reconstruct them. Figures use labels beginning `Hourly` even though Section II.B describes daily weather.
- [x] Regression tables shown in Figures 4–5 report nonrobust covariance. The exact intercept/dummy reference coding, zero-trip station-day construction, holiday treatment and matching algorithm require original code.
- [x] Ticket categories: text says “six” but actually enumerates seven: yearly pass/coupon, three-monthly pass/coupon, monthly pass/coupon, ticket. Coupons and three-month passes are omitted as negligible; the main reported categories are yearly pass, monthly pass and ticket. Retain every observed category in our descriptive pipeline until reviewed.
- [x] Results: positive weekday total coefficients in both methods; weekend difference estimate negative and level DID insignificant. Monthly-pass use decreases and annual-pass use increases on weekdays. These are the paper’s findings, not new causal estimates.
- [x] Limitations: no pass-sales data, no follow-up after March 2023, no direct evidence of renewal; network/service expansion may explain the positive result (Section VI).
- [x] Small arithmetic issue in the introduction: the paper calls the annual-pass increase 75%, but its stated HUF 5,000 to HUF 8,500 implies 70%. Confirm the underlying prices before carrying that percentage into the report.

## Before replication or extension

- [ ] Obtain original code, station list/45 excluded station codes, weather extract and exact temperature transformation.
- [ ] Confirm whether counts attach to origin station, destination station, or another attribution; code is needed for certainty.
- [ ] Confirm whether the matched control-year cutoff shifts by a day with weekday alignment and how 19 January enters each indicator.
- [ ] Review non-station exclusion against current raw labels and a verified station roster. Code-shaped labels alone are only a proxy.
- [ ] Decide how to address holidays, serial dependence, station expansion, seasonality and the December 2025 system break for the longer horizon. Final specification remains unselected.
- [ ] Marija: review this checklist and highlight reusable steps versus changes needed. Together: agree the first cleaning rules and analysis window in a 20–30-minute discussion.
