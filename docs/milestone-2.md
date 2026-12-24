# Milestone 2 — Ingestion and data quality

## What was built

The download command pins PaySim version 2. The profiler reads CSV chunks, validates fields, checks exact duplicates across chunks, and writes cleaned and quarantined CSVs. A separate balance profile examines movement assumptions by transaction type. Reports record the source checksum.

The raw file remains unchanged. Structurally invalid rows are quarantined. Duplicates and balance discrepancies are reported and retained for review. The cleaned CSV contains trimmed strings validated as numeric where appropriate. Explicit typed storage is planned for Milestone 3.

## Prerequisites and execution

Run from the repository root with Python 3.12. On this machine, use the full Python 3.12 executable if python still points to 3.8.

~~~powershell
& 'C:\Users\MANAN\AppData\Local\Programs\Python\Python312\python.exe' -m venv .venv
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt
& .\.venv\Scripts\python.exe -m src.ingestion.download
$csv = 'data/raw/kagglehub-cache/datasets/ealaxi/paysim1/versions/2/PS_20174392719_1491204439457_log.csv'
& .\.venv\Scripts\python.exe -m src.validation.profile_data --input $csv --output data/processed/run-2 --reports reports/run-2
& .\.venv\Scripts\python.exe -m src.validation.balance_profile --input $csv --output reports/run-2/balance_profile.json
& .\.venv\Scripts\python.exe -m pytest -q
~~~

The profiler refuses to replace existing outputs. Choose fresh directories for another run. The balance report requires its parent directory to exist. If Kaggle changes the filename, use the file path printed by the download command. Profiling uses temporary SQLite storage for duplicate detection and requires free disk space for the cleaned CSV and temporary database.

## Observed results

The full run is recorded in [data quality report](../reports/data_quality_report.md), [summary](../reports/data_quality_summary.json), and [balance profile](../reports/balance_profile.json).

- 6,362,620 rows, 11 columns, steps 1–743.
- No empty fields, structural failures or exact duplicate parsed rows were found.
- 8,213 rows have the synthetic fraud label, about 0.129% of transactions.
- All labels occur in TRANSFER and CASH_OUT. This is a property of the simulation and warrants caution when evaluating rules that use type.
- The origin balance diagnostic found 3,779,503 differences under its assumed movement equations. The destination diagnostic found 628,237 differences among 2,770,409 TRANSFER and CASH_OUT rows. These are checks of assumptions, not confirmed errors.

The first 100,000 rows inferred by Pandas had integer step and label fields, floating-point amounts and balances, and object columns for type and identifiers. The profiler separately parses numeric fields across the full file.

## Interpretation and limitations

The origin diagnostic assumes an increase for CASH_IN and a decrease for other types. The destination diagnostic assumes an increase for TRANSFER and CASH_OUT. Both use an absolute tolerance of 0.01. Balance values include zero pairs and other inconsistencies. Consult the per-type profile before using balance features. Post-transaction balances are excluded from initial real-time scoring.

Exact duplicate checks compare parsed raw strings. The source has no transaction ID, so identical rows would not prove duplicate events. The profiler retains them. Hashes identify candidate matches and a second pass verifies full rows when candidates exist.

## Checks before moving forward

Understand why structural validity does not establish balance consistency, why label prevalence matters, and why the raw file remains the reference. Milestone 3 will read the validated data using an explicit Spark schema and create time-aware features.
