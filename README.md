# MOL Bubi Project Laboratory

Analysis of recorded ridership and ticket use around the January 2023 price increase. Current descriptive outcomes cover 2022–2024. The customer regression uses earlier records for pre-change riding history and remains provisional pending agreement on its sample and comparison periods.

## Script folders

- `scripts/data_cleaning/` — source audit, data cleaning, ticket classification and descriptive counts.
- `scripts/regression/` — customer logistic regression and sensitivity checks.
- `scripts/figures/` — figures and geographic maps.
- `scripts/validation/` — checks of the data and results.
- `scripts/documents/` — preparation of Google Doc text updates.
- `scripts/archive/previous_analysis/` — earlier analyses and plots, kept for reference.
- `scripts/archive/documents/` — earlier PDF/Word builders and wording edits.

## Current workflow

Run these commands from the project directory, in order:

```sh
.venv/bin/python scripts/data_cleaning/complete_professor_analysis.py
.venv/bin/python scripts/regression/fit_customer_logit.py
MPLCONFIGDIR=/private/tmp/bubi-mpl .venv/bin/python scripts/figures/make_final_figures.py
.venv/bin/python scripts/validation/validate_final_analysis.py
```

The first command prepares the cleaned summaries and customer model inputs. The second runs the regression, the third creates figures/maps, and the fourth validates the results. Re-running these commands overwrites their derived outputs.

The cleaning script requires the original workbooks in `data/raw/`, the professor's `materials/Ticket_type_inventory_BZ.xlsx`, and the existing checksum audit at `output/file_coverage.csv`. The figures script also requires the cached basemap at `tmp/budapest_basemap.tif`. Full environment versions are in `requirements-analysis.txt`.

`prepare_final_doc_update.py` in `scripts/documents/` prepares scoped edits from the saved Google Doc snapshot. It does not itself publish changes to Google Docs and should not be run against a stale snapshot.

## Data and results

- `data/raw/` — unchanged original monthly workbooks.
- `data/processed_private/` — local customer-level intermediate data; excluded from git and shared result packages.
- `materials/` — source documents and supervisor attachments.
- `output/final_analysis/` — current aggregate results, model estimates, maps and figures.
- `output/final_analysis/METHODS_AND_RESULTS.txt` — definitions, assumptions, results and reproducibility details.
- Other output folders contain earlier result versions.

The current cleaning retains recorded durations of at least 60 seconds, excludes operational endpoints and uses the professor's ticket grouping. Results describe observed use and associations, not an isolated causal price effect. Historical coverage extends beyond 2024, but the supervisor's system-change restriction prohibits using records after 24 December 2025 without further review.

## Original source audit

The existing source audit is retained separately from the current analysis:

```sh
MPLCONFIGDIR=/private/tmp/bubi-mpl .venv/bin/python scripts/data_cleaning/build.py
.venv/bin/python scripts/validation/validate.py
.venv/bin/python scripts/data_cleaning/summarize_audit.py
```

These commands regenerate the earlier audit outputs, not the current cleaned analysis. Archived scripts also reproduce earlier versions and should not be used for the current results. Historical research notes are retained in `reports/` with their original dates.
