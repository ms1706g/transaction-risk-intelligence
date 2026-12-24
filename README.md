# Transaction Risk Intelligence

An end-to-end analytics project exploring how explainable transaction rules can help prioritize reviews in a synthetic mobile-money dataset. The project follows PaySim data from validation and feature engineering through SQL analysis, chronological rule evaluation, and a published Tableau overview.

> **Important:** PaySim is a simulator. Its labels are synthetic and do not establish that a transaction is real fraud. An alert is a prompt for review, not a conclusion.

## Start here

- [Published Tableau overview](https://public.tableau.com/app/profile/manan.shiva/viz/Book1_17981391346270/FraudTransactionRiskOverview)
- [Milestone guides](docs/)
- [Tableau data and build guide](dashboards/tableau/README.md)
- [Data quality report](reports/data_quality_report.md)
- [Milestone 8: tests and repository notes](docs/milestone-8.md)
- [GitHub repository](https://github.com/ms1706g/transaction-risk-intelligence)

The Tableau workbook currently publishes one overview dashboard. The repository also contains aggregate exports and a guide for the broader dashboard suite; that full suite is not yet represented in the published workbook.

## The question

How do explainable alert rules trade off synthetic fraud labels caught against transactions that would need review?

This project validates the source data, summarizes transaction patterns, builds features from prior activity, and compares rules on a later test period. It keeps the alert workload and missed labels visible so the results are not reduced to a single score.

## What’s included

- Chunked validation for schema, values, duplicates, labels, and balance diagnostics
- PySpark processing and strictly prior activity features
- BigQuery tables, a normalized view, and ten analytical SQL queries
- Explainable amount, frequency, behavior, and combined rules
- Chronological threshold selection and held-out test evaluation
- Identifier-free aggregate CSV exports for Tableau
- A published Tableau overview and milestone-by-milestone project notes

## Pipeline at a glance

```text
PaySim CSV
   ├── Python/Pandas validation ──> quality report and quarantined rows
   └── PySpark feature processing ─> typed Parquet and prior activity features
                                      ├── BigQuery ─> ten descriptive analyses
                                      └── Python rules ─> frozen thresholds
                                                           └── test evaluation
                                                                └── Tableau exports
```

The rules use a chronological split: training on steps 1–520, validation on 521–594, and final testing on step 595 onward. Test labels are used to measure the frozen rules, not to choose their thresholds.

## Dataset and data quality

The project uses version 2 of the [PaySim dataset](https://www.kaggle.com/datasets/ealaxi/paysim1), a synthetic mobile-money transaction simulator. It contains 6,362,620 transactions across 11 fields and simulated steps 1–743. There are 8,213 synthetic `isFraud` labels. The validation run found no invalid rows, blank fields, or exact duplicate rows.

The checks also found many balance movements that do not match the assumed equations: 3,779,503 origin rows and 628,237 of 2,770,409 checked destination rows. These are diagnostic mismatches, not confirmed data errors. Balance fields are excluded from the initial scoring rules.

The dataset does not provide confirmed real-world investigations or reliable merchant identities. In particular, `nameDest` is not treated as a merchant identifier. More detail is in the [data notes](data/README.md) and [quality report](reports/data_quality_report.md).

## Findings

- `CASH_OUT` accounts for 35.2% of transactions and 50.1% of synthetic labels. `TRANSFER` accounts for 8.4% of transactions and 49.9% of labels. Their label rates are 0.184% and 0.769%, respectively.
- Transactions above 1 million dataset units make up 2.1% of volume and 32.9% of labels, with a 2.07% label rate.
- On the held-out test period, the frozen amount rule raised 1,127 alerts. It caught 401 of 1,654 labels, missed 1,253, and produced 726 false positives. Precision was 35.6%, recall 24.2%, and F1 28.8%.

These findings describe PaySim’s simulated labels and this project’s time split. They are not estimates of real-world performance. The amount rule may be useful as one triage signal, but its false positives and missed labels make it unsuitable as a standalone decision.

## How the project works

### Validation and features

`src/validation/profile_data.py` reads the CSV in chunks and checks its header, numeric fields, allowed transaction types, labels and flags, identifiers, duplicates, and balance arithmetic. Invalid rows can be written to quarantine for review.

`pyspark/transaction_processing.py` reads the data with an explicit schema and computes activity from earlier simulated steps. Same-step transactions share the same prior history because their ordering is unknown. The full run produced 16 origin-hash Parquet parts, with summary counts matching the source profile.

### BigQuery analysis

The BigQuery `risk_analytics` dataset contains a raw table and a normalized view. Ten standalone queries examine transaction types, amount bands, account activity, balances, and simulated time. The query exports are in [`reports/bigquery/`](reports/bigquery/), and the query descriptions are in [Milestone 4](docs/milestone-4.md).

### Rules and evaluation

The project compares four explainable strategies: amount, prior frequency, amount relative to prior activity, and a combined signal. Thresholds are selected using training distributions and validation labels under an illustrative 1% validation review cap. That cap is a project scenario, not a known operational capacity.

The rules do not use transaction type, synthetic labels, the existing simulator flag, or post-transaction balances as predictive inputs. The existing simulator flag is included only as a comparison. See [Milestone 5](docs/milestone-5.md) for selection and [Milestone 6](docs/milestone-6.md) for test results and sensitivity analysis.

## Tableau

The [published overview](https://public.tableau.com/app/profile/manan.shiva/viz/Book1_17981391346270/FraudTransactionRiskOverview) shows full-dataset transaction volume, label rate by transaction type, daily transaction trend, and strategy test results. The strategy table includes alert counts alongside F1 and precision.

Aggregated, identifier-free CSVs are in [`dashboards/tableau/data/`](dashboards/tableau/data/). The [Tableau guide](dashboards/tableau/README.md) describes the data sources and planned views. The published workbook currently contains the overview dashboard; the additional dashboard suite described in that guide remains future work.

## Run it locally

### Requirements

- Python 3.12
- Java 21 for local Spark processing
- Kaggle access to download PaySim
- Google Cloud CLI and BigQuery Sandbox access for the cloud workflow

Create and activate a virtual environment, then install dependencies:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Download the dataset with KaggleHub (account access may be required):

```powershell
python -m src.ingestion.download
```

The milestone guides contain the commands and prerequisites for each stage: [Milestone 2](docs/milestone-2.md), [Milestone 3](docs/milestone-3.md), and [Milestone 4](docs/milestone-4.md). The full source data and Spark Parquet output are intentionally kept outside Git.

To rerun threshold selection and test evaluation, use new output filenames because the checked-in report files already exist:

```powershell
python -m src.risk_rules.thresholds --input 'D:\TransactionRiskIntelligence-Spark\parquet' --output reports/risk_thresholds_rerun.json --validation-csv reports/strategy_validation_rerun.csv
python -m src.risk_rules.evaluate_test --input 'D:\TransactionRiskIntelligence-Spark\parquet' --test-output reports/strategy_test_rerun.csv --sensitivity-output reports/review_cap_sensitivity_rerun.csv --json-output reports/test_evaluation_rerun.json
python scripts/build_tableau_exports.py
```

The input path above is the location used for the completed local run; change it if your Parquet files are stored elsewhere.

## Tests

Run the standard local test suite from the repository root:

```powershell
.\.venv\Scripts\python.exe -m pytest tests -q
```

The last verified run in this workspace passed **21 tests** and skipped **1 optional Spark test**. To include the Spark test, use the Windows helper in an environment that permits the local JVM socket:

```powershell
.\scripts\run-spark-windows.ps1 -RunTests -ScratchDirectory '.venv/tmp'
```

Milestone 8 records a full Spark-enabled run of 22 passing tests. A Jupyter path deprecation warning was reported in that run.

## Project layout

```text
data/                 dataset instructions; raw and processed files are ignored
dashboards/tableau/   aggregate CSVs, export script inputs, and Tableau guide
docs/                 architecture and milestone guides
pyspark/              Spark feature pipeline
reports/              quality, BigQuery, threshold, and test outputs
scripts/              BigQuery, Spark, and Tableau export helpers
sql/                  schema, quality checks, and ten analysis queries
src/                  ingestion, validation, and risk-rule modules
tests/                Python, SQL, and Spark feature tests
```

## Limitations

PaySim is synthetic, and the labels are not verified cases of financial crime. Amounts are dataset units, steps represent simulated hours, and transaction order within a step is unknown. The 1% review cap is an assumption. Test-period results do not predict production performance. Any real-world use would need independently validated data, governance, and human review.

The project’s code, queries, reports, and decisions are available for review. AI tools assisted with development; understand and verify the work before presenting or extending it.
