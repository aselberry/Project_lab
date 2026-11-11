# Data-and-method audit — 26 October 2026

## Can we construct daily counts by pass type?

Yes, structurally: the pipeline produces 1,680 observed daily totals and a corresponding sparse breakdown by the recorded pass labels, from 2021-05-20 through 2025-12-24. The retained total is 14,179,625. These are provisional descriptive counts. Semantic harmonization of pass products, station matching and the timezone still require review before regression.

## Coverage and quality

- 59 consecutive monthly files, May 2021–March 2026; no missing filename month. 14,293,879 raw rental records inspected. Per-file SHA-256, actual timestamps and missing dates are in `output/file_coverage.csv`.
- First observed trip: 2021-05-20 12:41:52. Last observed trip: 2026-03-06 04:47:48. March 2026 ends on 6 March, so its filename does not indicate a complete month.
- May 2021 begins on 20 May (12 observed days). Interior months through December 2025 have records on every calendar day. This tests date presence, not completeness of every trip or hour.
- Supervisor cutoff: 24 December 2025 inclusive. 114,251 rows start after the cutoff, including all January–March 2026 records. December 2025 has 31 raw observed dates but only 24 included dates and is plotted as partial.
- 28 raw rows have missing pass labels; retained as `__MISSING__`. No missing trip UID or customer field was found. ID stability, meaning and suitability for individual histories remain unverified.
- 0 duplicate UID/full-row fingerprints and 0 conflicting repeated UIDs found. This is a hash-based audit; cross-schema row equality remains a limitation.
- 687 recorded durations disagree with naive elapsed time by over one second. Follow-up finds every discrepancy is exactly ±3,600 seconds, in March/October files, consistent with clock changes. 116 nonpositive wall-clock intervals are retained because a positive source duration explains that one-hour difference. No timezone conversion is applied.
- 3 rows fail the final timestamp/elapsed validity rule: each has equal start/end timestamps and recorded duration zero (June 2023, August 2023 and May 2025). Exclusion flags may overlap; use included-row counts rather than adding all diagnostics.
- 1,116,434 raw rows do not have both endpoints matching the four-digit station-code prefix. This includes missing/other labels and is not proof of an invalid trip. Main counts retain them; a station-like sensitivity count is supplied.
- 25 distinct raw pass labels across all inspected files. Case variants such as `Éves bérlet` / `Éves Bérlet` and `Éves kupon` / `Éves Kupon` / `éves kupon` are preserved. Winter passes, student/corporate coupons, PAYG and subvouchers must be reviewed before grouping products.

## Column audit and schema changes

Canonical fields: trip UID; start/end timestamps; recorded duration; start/end place labels; start/end latitude/longitude; customer field; bike ID/number; recorded product label. Bike fields vary and are not used for counts. Exact originals, canonical mapping and per-column missingness are in `output/columns.csv`.

December 2021 raw sheet: `UID, Start time, End time, Duration, Rental place, Return place, Start lat, Start lng, End lat, End lng, Customer, Bike number, Termek`; 68,762 records, no missing cells across these columns.

December 2025 raw sheet: `uid, start_time, end_time, duration, start_place_id, end_place_id, start_lat, start_lng, end_lat, end_lng, cust_id, bike_name, coupon_name`; 87,797 records. Six records lack end place/latitude/longitude; other columns have no missing values. End-place labels are still human-readable station strings despite the `_id` header.

Select raw rental sheets explicitly: October 2021 starts with a pivot sheet, and June–August 2023 include `Adatbazis` and `Tisztitott`. Existing preparation is preserved, not reused without verification.

## Network, weather and user limitations

Station prefixes and names permit observation-based network diagnostics, not a verified roster or opening dates. In December 2021 there are 155 observed origin codes versus 304 in December 2025; raw December 2025 destinations show 325 codes. These counts are affected by endpoint naming and records, so they cannot be treated as official network capacity. See `output/monthly_observed_network.csv` and station first/last observations.

No standalone station metadata, opening dates, weather files or original analysis code was found in the accessed monthly folder, project_Lab folder or relevant attachments. Prior derived workbook sheets exist but do not establish the full original methodology. NASA POWER is the earlier paper's weather source; new weather acquisition and final control selection are pending.

Customer fields are present but do not demonstrate stable person-level identifiers, purchases, pass expiration or renewal. Supervisor annotation explicitly questions user-level data availability. No retention/renewal analysis has been performed.

## Validation and interpretation

`scripts/validate.py` independently aggregates the December 2021 and December 2025 originals and checks equality with delivered daily category counts; it also reconciles daily/monthly/source totals, cutoff, key uniqueness, station-proxy bounds and monthly shares. Results are in `output/validation.json`. Plots were visually inspected.

Full-month seasonality is substantial. Monthly share changes can reflect product label changes, winter products and service expansion as well as behavior. No price-effect regression, final comparison period or causal conclusion has been selected.
