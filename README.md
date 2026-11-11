# MOL Bubi — long-term January 2023 price-change project

First work package: source audit, reproducible descriptive trip counts and monthly plots. All results are provisional descriptions, not estimates of the price effect. Read `reports/source_register.md`, `reports/previous_study_checklist.md` and `reports/progress.md` before modeling.

## Run

Python was chosen provisionally for reproducible Excel ingestion; joint agreement with Marija is still pending. Tested with Python 3.12 and the pinned packages in `requirements.txt`.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
MPLCONFIGDIR=/tmp/bubi-mpl .venv/bin/python scripts/build.py
.venv/bin/python scripts/validate.py
.venv/bin/python scripts/summarize_audit.py
```

Put original monthly `YYYY_MM.xlsx` workbooks in `data/raw/`. Run from any directory; paths default relative to this project. Use `--raw /path/to/files --out /path/to/output` for a separate run. Do not extend `--cutoff` past 2025-12-24 without resolving the supervisor’s system-change restriction. Original files are read only. Each run regenerates the duplicate index and derived outputs.

## Outputs

- `output/file_coverage.csv`: per-file checksum, selected sheet, actual start timestamps, missing dates, quality flags and included rows.
- `output/columns.csv`, `sheets.csv`, `pass_categories.csv`: schema, missingness and actual raw category labels.
- `output/daily_trips_by_pass.csv`: `date, pass_type, trips, station_like_trips`. Sparse daily category counts: missing rows mean zero only on known observed days; absent days are unknown, never silently zero-filled.
- `output/daily_trips.csv`, `monthly_totals.csv`, `monthly_trips_by_pass.csv`: reconciled totals and shares.
- `output/station_observations.csv`: station-code/label first and last observed dates by file and endpoint. These are **not opening/closure dates**.
- `output/monthly_trips.png`, `monthly_pass_shares.png`: descriptive figures. The main share figure shows six largest raw labels plus a clearly labelled sum of the rest; `monthly_pass_shares_all_labels.png` shows each recorded label separately.

## Provisional cleaning decisions

1. Select the named `nextbike` rental sheet when available; otherwise first sheet must have recognized rental headers. October 2021’s leading pivot sheet is not raw data. Never concatenate raw and existing cleaned sheets.
2. Map known header variants explicitly, preserving original categories. `Termék`, `Termek`, `termek`, `termek.Termék`, and `coupon_name` map to recorded pass type; semantic equivalence remains to be confirmed. Preserve missing labels as `__MISSING__`; do not merge coupon/pass variants.
3. Preserve source wall-clock timestamps; timezone is undocumented. No UTC/Budapest conversion. Count by start date. Exclude unparseable start/end timestamps or end <= start, except when a positive recorded duration differs from wall-clock elapsed time by exactly one hour. Retain and flag that clock-change-like pattern without asserting a timezone. Flag all duration discrepancies; unusually long positive trips remain included pending a separate duration-threshold decision.
4. Exclude start dates after 24 December 2025. This leaves December 2025 partial; May 2021 may also be partial. A filename is not proof of complete calendar coverage.
5. Detect duplicate trip records using UID plus pandas’ 64-bit fingerprint of all original columns. Identical fingerprints are retained once; this is a pragmatic hash-based duplicate check, not a cryptographic proof of row identity. Conflicting records with the same UID are flagged and retained pending adjudication. Fingerprints can change with schemas, so cross-schema duplicates need additional review. SHA-256 separately verifies original file integrity.
6. Main series includes all valid endpoint types. A sensitivity series requires both endpoint labels to start with four digits and a hyphen. This is a station-like proxy, not an authoritative station roster. No station/network matching or paper-specific category exclusions are imposed yet.
7. Aggregate only observed trip dates. Do not infer zero-trip dates, stable customers, pass purchases/renewals, or causal effects from these outputs. Broad seasonality and network change must be resolved before choosing comparison periods and regression design.

Private raw records, customer identifiers and source correspondence stay local. `.gitignore` prevents accidental inclusion of raw data and correspondence in a future repository; no repository or remote has been created.
