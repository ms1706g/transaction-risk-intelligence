# Milestone 4 — BigQuery analytics

## Scope

Load the Spark Parquet parts into one BigQuery table and create a view with consistent column names. Ten analytical queries examine transaction types, amounts, account activity, balances and simulated time. This milestone provides descriptive analysis. Rule thresholds will be selected using chronological training and validation periods in Milestone 5.

The SQL was parsed and its query columns checked locally with SQLGlot. A BigQuery Sandbox project is connected and the `risk_analytics` US dataset was created. All 16 Parquet parts are loaded into `transactions_raw`. The normalized `transactions` view was created in BigQuery. The full-table quality query reports 6,362,620 transactions, 8,213 fraud labels and zero invalid labels, flags, amounts or missing identifiers; the observed step range is 1–743. Analysis queries 01–10 ran successfully against the complete table, with CSV outputs saved under `reports/bigquery/`.

## Setup

1. Create or select a Google Cloud project without billing enabled for the BigQuery sandbox. Open BigQuery Studio in the console. Choose a project ID you control.
2. Install the [Google Cloud CLI](https://cloud.google.com/sdk/docs/install) with the BigQuery command-line tool. In a new PowerShell window, check that `gcloud` and `bq` are available.
3. Authenticate with `gcloud auth login`. The launcher passes the project ID explicitly. The example uses the US multi-region for the dataset.
4. Confirm the Milestone 3 Parquet directory and its adjacent summary JSON exist.

Google documents sandbox limits, including automatic expiration after 60 days, in the [sandbox guide](https://cloud.google.com/bigquery/docs/sandbox). The [batch loading guide](https://cloud.google.com/bigquery/docs/batch-loading-data) describes loading local files. Keep the local Parquet and reports for reproducibility.

## Create and load

Run from the repository root. Replace the example project ID with your own.

~~~powershell
$project = 'your-project-id'
& .\scripts\bigquery.ps1 -ProjectId $project -Action Init
& .\scripts\bigquery.ps1 -ProjectId $project -Action Load -ParquetDirectory 'D:\TransactionRiskIntelligence-Spark\parquet'
& .\scripts\bigquery.ps1 -ProjectId $project -Action Schema
& .\scripts\bigquery.ps1 -ProjectId $project -Action Query -Query quality
~~~

Init creates the `risk_analytics` dataset in US. Load creates `transactions_raw` from the first part and appends the remaining parts. It refuses to start if the table already exists or the part count disagrees with the Spark summary. Schema creates or replaces the `transactions` view. Check that quality returns 6,362,620 transactions and 8,213 fraud labels with zero invalid labels and amounts.

If a load fails partway through, inspect the table and job history before retrying. The launcher leaves the partial table in place. Use a fresh dataset or deliberately remove the incomplete table in the console before starting a new load. The dataset name is fixed by the SQL and launcher.

## Run and export

~~~powershell
& .\scripts\bigquery.ps1 -ProjectId $project -Action DryRun -Query '01'
& .\scripts\bigquery.ps1 -ProjectId $project -Action Query -Query '01'
New-Item -ItemType Directory -Force -Path reports/bigquery | Out-Null
& .\scripts\bigquery.ps1 -ProjectId $project -Action Export -Query '01' -ExportPath reports/bigquery/type_distribution.csv
~~~

Use a new export filename each time. Dry runs require the dataset and view to exist. Query and Export run actual queries. Review estimated bytes before running large queries. Keep origin-level output from query 03 for local investigation.

## Analytical questions

| Query | Output and interpretation |
|---|---|
| 01 | Counts and fraud-label rates by type. Compare rate with transaction volume. |
| 02 | Label counts and labelled amounts by fixed amount band. Bands are descriptive. |
| 03 | Most active origins over the full period. High activity can be legitimate. |
| 04 | Label rates by prior 24-step activity band and type. Small groups need caution. |
| 05 | Label rates above and below each type's approximate 99th percentile. This full-period benchmark is retrospective. |
| 06 | History availability and average amount ratio by type. Null ratios indicate missing or zero baselines. |
| 07 | Balance movement differences by type under the documented equations. These are diagnostic counts. |
| 08 | Volume, label rate and labelled amount by simulated day. The source supplies steps without calendar dates. |
| 09 | Each type's share of transactions and fraud labels. Compare concentration with within-type rates. |
| 10 | Gaps between active hours for origins. Same-hour event order is unknown. |

Each query is a standalone SQL file. Query 01 is in `sql/transaction_analysis.sql`. Queries 02–10 are in `sql/analysis/`. The view preserves source labels for evaluation and the simulator flag for comparison. Neither is a predictive feature.

## Schema and limitations

Parquet supplies the raw table schema. BigQuery maps Spark integers to INT64, doubles to FLOAT64 and strings to STRING. The view renames columns and preserves the simulated step. The balance checks use a tolerance of 0.01 and the same assumptions as Milestone 2.

Query 05 uses all steps for exploration. Its percentile cannot serve as a final holdout threshold. Amount bands use the dataset's amount units. Destination IDs do not establish merchant identity. Synthetic labels cannot establish real-world financial crime.

## Current cloud retry status

The connected Sandbox project ID is `gen-lang-client-0843130047`. The Google Cloud CLI is installed and authenticated, and the existing `scripts/bigquery.ps1` runner was used. Parts 01–15 were appended to the original part 00 without replacing it. The resulting table count matches the Spark summary: 6,362,620 rows and 8,213 fraud labels. The quality query and all ten analyses passed and ran against the full table. Full-table dry-run estimates ranged from about 101.8 MB to 314.5 MB. Query result exports are in `reports/bigquery/analysis_01.csv` through `analysis_10.csv`, with the quality output in `reports/bigquery/quality.csv`.

The full-table load and analysis are complete. The Sandbox expires tables and views after 60 days; see Google's [sandbox guide](https://cloud.google.com/bigquery/docs/sandbox).

## Before moving forward

The quality query and all ten analytical queries have run against the complete table. Counts match the [Spark summary](../reports/spark_full_summary.json). Review the CSV outputs and dry-run estimates, then continue with Milestone 5 validation and threshold selection. Understand how the CTEs, conditional counts and window functions answer each question.
