# Preliminary findings for 2022 to 2024

The three-page PDF is a descriptive update for supervisor review, not a formal paper or regression result. Every headline statistic and figure uses 1 January 2022 to 31 December 2024, the period communicated to Berezvai on 27 October 2026. He requested initial findings before suggesting regression ideas in his reply on 28 October. This brief has not been emailed or uploaded.

Source: the validated daily aggregates and coverage/network diagnostics in the parent output directory. Original rental files are unchanged. `pass_display_mapping.csv` records the display grouping; only capitalization variants of the same label are combined. Coupons are not merged with passes.

Reproduce analysis and figures with `.venv/bin/python scripts/archive/previous_analysis/prepare_findings.py` from the project directory. Build the PDF with the bundled Python runtime using `scripts/archive/documents/build_findings_brief.py` (requires reportlab and the Arial fonts referenced in the builder). `summary.json`, annual/monthly CSVs and figure PNGs provide the supporting numbers.

Checks: 36 monthly files; 1,096 observed dates matching the full calendar range; 9,959,348 retained trips; reconciliation with the original coverage audit; monthly product shares sum to one. The PDF was rendered and all three pages visually checked.
