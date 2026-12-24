# PaySim data

Obtain the CSV from the [PaySim Kaggle distribution](https://www.kaggle.com/datasets/ealaxi/paysim1). Download and extract the archive into `data/raw/`. Keep the source file unchanged. Raw data is excluded from Git.

## Local download

KaggleHub downloaded version 2 to `data/raw/kagglehub-cache/datasets/ealaxi/paysim1/versions/2/PS_20174392719_1491204439457_log.csv`.

- File size: 493,534,783 bytes
- SHA-256: `16910F90577B0D981BF8FF289714510BB89BC71BFF7D3F220F024E287E4EEA6B`
- Header verified against the 11 fields below. Full-file profiling found 6,362,620 rows, zero empty fields, zero invalid rows and zero exact duplicate rows. The step range is 1–743, with 8,213 synthetic fraud labels. Numeric parsing succeeded for the expected fields.

To download again, install `kagglehub` in your Python environment and set `KAGGLEHUB_CACHE` to an absolute path under `data/raw/kagglehub-cache`. Call `kagglehub.dataset_download("ealaxi/paysim1")` and record the returned version path and checksum.

## Verification

Record the download date, source URL, original filename and SHA-256 checksum. Inspect the header, inferred types, row count, distinct transaction types and step range before writing transformations. Check nulls, exact duplicate rows, invalid amounts and balance discrepancies by type. The current results are in the [data-quality report](../reports/data_quality_report.md) and [summary](../reports/data_quality_summary.json).

## Expected fields

| Field | Expected meaning |
|---|---|
| `step` | Simulated hourly step |
| `type` | Transaction category |
| `amount` | Transaction amount |
| `nameOrig` | Origin identifier |
| `nameDest` | Destination identifier, not necessarily a merchant |
| `oldbalanceOrg`, `newbalanceOrig` | Origin balance before and after |
| `oldbalanceDest`, `newbalanceDest` | Destination balance before and after |
| `isFraud` | Synthetic evaluation label only |
| `isFlaggedFraud` | Existing simulator flag for comparison only |

These are expected fields. Confirm names and types against the downloaded file. Preserve identical rows until their meaning is assessed because the source has no explicit transaction ID.
