# Milestone 1 checklist

- [x] Inspect the workspace and Git status.
- [x] Select the PaySim source and record limitations.
- [x] Define architecture, scope and leakage boundaries.
- [x] Check installed software. Python 3.12.3, Java 21 and Git are available. The default Python is 3.8.7.
- [x] Document expected schema and verification steps.
- [x] Obtain the source CSV and verify its header and checksum. See `data/README.md`.
- [x] Verify full-file dimensions and inspect inferred types in Milestone 2.
- [x] Record initial data-quality observations in the Milestone 2 report.

## Execution

Download and extract the dataset as described in `data/README.md`. In PowerShell, use `Get-FileHash -Algorithm SHA256 -LiteralPath <path-to-csv>` to record the checksum. Use `Get-Content -LiteralPath <path-to-csv> -TotalCount 2` to inspect the header and first row. Replace the placeholder with the actual path.

The next milestone will implement full-file profiling and validation. Check that the file is the intended distribution before proceeding. Avoid loading the entire CSV into a spreadsheet.
