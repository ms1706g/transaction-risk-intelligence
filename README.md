# Transaction Risk Intelligence

An educational financial crime analytics project built on PaySim, a synthetic mobile-money simulator. It combines chunked data validation, PySpark feature engineering, BigQuery SQL, explainable alert rules, chronological evaluation and Tableau-ready aggregate exports.

An alert is a review signal, not proof of financial crime. PaySim labels are synthetic and do not establish real-world detection performance.

## Project status

Milestones 1–8 are implemented and documented. The full 6,362,620-row dataset is loaded in BigQuery Sandbox; quality checks and all ten analysis queries pass. Frozen rules were evaluated on the untouched test period. Tableau Public includes a published executive transaction volume dashboard. See the [milestone guides](docs/), [Milestone 8 test report](docs/milestone-8.md), [Tableau workbook](https://public.tableau.com/app/profile/manan.shiva/viz/Book1_17981391346270/Dashboard1) and [Tableau handoff](dashboards/tableau/README.md).

## Business question and objectives

How do explainable transaction alert rules trade off synthetic fraud labels detected against legitimate transactions sent for review?

- Validate the source schema, values, duplicates and balance arithmetic.
- Engineer prior-activity features using only earlier simulated hours.
- Use BigQuery Standard SQL to describe amount, type, activity, balance and time patterns.
- Select thresholds with chronological training and validation periods.
- Compare test-set confusion counts, precision, recall, F1, false-positive rate and alert workload.
- Prepare identifier-free aggregate outputs for Tableau.

## Architecture

```text
PaySim CSV
   ├── chunked validation ──> clean and quarantined CSVs + quality report
   └── PySpark DataFrames ──> typed Parquet + prior-activity features
                                  ├── BigQuery raw table + normalized view
                                  │      └── ten analytical SQL outputs
                                  └── training/validation threshold selection
                                         └── frozen test evaluation
                                                └── aggregate Tableau CSVs
```

Python and Pandas validate the source in chunks. PySpark reads the CSV directly, computes strictly prior 24-step and all-history features, and writes Parquet. BigQuery stores the Parquet parts and runs the SQL analyses. Python selects thresholds on steps 1–520 and 521–594, then evaluates those frozen rules on steps 595 onward.

## Dataset and limits

The project uses version 2 of the [PaySim Kaggle distribution](https://www.kaggle.com/datasets/ealaxi/paysim1). The [original simulator paper](https://www.msc-les.org/proceedings/emss/2016/EMSS2016_249.pdf) describes its synthetic transaction patterns. The source has 6,362,620 transactions, 11 fields, 8,213 `isFraud` labels and steps 1–743. The validated source has no invalid rows, exact duplicate rows or empty fields.

PaySim does not provide confirmed real-world investigations or reliable merchant identities. `nameDest` is not treated as a merchant identifier. Balance movements are inconsistent: 3,779,503 origin rows differ from the assumed balance equation; 628,237 of 2,770,409 checked destination rows differ. Balances are diagnostic and excluded from the initial scoring rules. See [data documentation](data/README.md) and the [quality report](reports/data_quality_report.md).

## Technology

- Python 3.12, Pandas, PyArrow and PySpark 4
- BigQuery Sandbox and Standard SQL
- NumPy for threshold application and confusion metrics
- SQLGlot for local SQL parsing and column validation
- pytest for validation, rule, SQL and Spark feature checks
- Tableau Public handoff with aggregated CSVs

## Implemented pipeline

### Data validation

`src/validation/profile_data.py` checks the exact header, numeric parsing, finite and nonnegative values, transaction types, binary labels and flags, blank identifiers, exact duplicates and balance diagnostics. It processes CSV chunks and writes invalid records to a quarantine file. Current result: 6,362,620 valid rows, zero invalid rows, zero exact duplicates and 8,213 labels.

### PySpark features

`pyspark/transaction_processing.py` loads the CSV with an explicit schema and calculates the prior transaction count, amount and average over the preceding 24 steps, plus all-history count and amount-to-prior-average ratio. Same-step transactions are excluded from prior features. Full output consists of 16 origin-hash Parquet parts; the Spark summary matches the source profile.

### BigQuery

The `risk_analytics` dataset contains `transactions_raw` and a normalized `transactions` view. Ten standalone SQL files answer the questions documented in [Milestone 4](docs/milestone-4.md). The full table has 6,362,620 rows and 8,213 labels; the quality query found zero invalid labels, flags, amounts or missing identifiers. Query exports are in `reports/bigquery/`.

### Explainable rules and evaluation

Strategy A flags amounts at or above a training percentile. Strategy B uses prior 24-step frequency; Strategy C uses amount relative to prior origin activity; Strategy D combines the signals. Threshold selection uses training distributions and validation labels, with an illustrative 1% validation review cap. No transaction type, label, simulator flag or post-transaction balance is used as a predictive signal.

The split is chronological: train steps 1–520, validation 521–594 and test 595 onward. On the 123,580-row test period, the frozen amount threshold of 1,620,119.14 flagged 1,127 transactions, caught 401 of 1,654 labels and missed 1,253. It had 726 false positives, 35.6% precision, 24.2% recall, 28.8% F1 and a 0.60% false-positive rate. Frequency and behaviour selected no alerts; the combined rule matched the amount rule. The existing simulator flag caught 8 labels with no false positives, for 0.48% recall. See [Milestone 5](docs/milestone-5.md) and [Milestone 6](docs/milestone-6.md).

## Evidence-backed findings

1. `CASH_OUT` is 35.2% of volume and 50.1% of labels; `TRANSFER` is 8.4% of volume and 49.9% of labels. Their within-type label rates are 0.184% and 0.769%, respectively.
2. Transactions above 1 million are 2.1% of volume and 32.9% of labels. Their label rate is 2.07%; high amount is a useful concentration signal in this synthetic dataset, not a fraud determination.
3. The frozen amount rule’s 1,127 test alerts included 726 transactions not labelled fraudulent. It caught 24.2% of test labels and missed 1,253, showing the review workload and recall trade-off.

An appropriate project recommendation is to treat amount alerts as one triage signal and retain human review; the observed false-positive workload and missed labels make this rule unsuitable as a standalone decision. Any real use would require independently validated, appropriately governed data and a review-capacity decision.

## Tableau package

Aggregated CSVs are in [`dashboards/tableau/data/`](dashboards/tableau/data/). They include full-data KPIs, type and amount patterns, time trends, balance diagnostics, anonymous activity bands and test strategy results. No account identifiers are included. The [Tableau guide](dashboards/tableau/README.md) defines the planned dashboard suite, calculated fields, filters and tooltips. The current [published Tableau Public workbook](https://public.tableau.com/app/profile/manan.shiva/viz/Book1_17981391346270/Dashboard1) contains the executive transaction volume view.

## Setup and execution

Use Python 3.12 and Java 21 for local Spark. Create an environment and install the project requirements:

~~~powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
~~~

The dataset download uses KaggleHub and may require Kaggle account access:

~~~powershell
python -m src.ingestion.download
~~~

For processing commands, BigQuery setup and export steps, follow the [Milestone 2](docs/milestone-2.md), [Milestone 3](docs/milestone-3.md) and [Milestone 4](docs/milestone-4.md) guides. The verified full BigQuery table and current result exports already exist for this project.

Reproduce threshold selection and test evaluation with new output filenames because the checked-in report paths already exist:

~~~powershell
python -m src.risk_rules.thresholds --input 'D:\TransactionRiskIntelligence-Spark\parquet' --output reports/risk_thresholds_rerun.json --validation-csv reports/strategy_validation_rerun.csv
python -m src.risk_rules.evaluate_test --input 'D:\TransactionRiskIntelligence-Spark\parquet' --test-output reports/strategy_test_rerun.csv --sensitivity-output reports/review_cap_sensitivity_rerun.csv --json-output reports/test_evaluation_rerun.json
python scripts/build_tableau_exports.py
~~~

The full BigQuery CLI workflow, table schema and query commands are in [Milestone 4](docs/milestone-4.md). Tableau data sources and dashboard construction steps are in the [Tableau guide](dashboards/tableau/README.md).

## Testing

Run the local Python and SQL checks:

~~~powershell
python -m pytest tests -q
~~~

Run the optional local Spark test using the Windows helper, which sets a short writable scratch path:

~~~powershell
.\scripts\run-spark-windows.ps1 -RunTests -ScratchDirectory '.venv/tmp'
~~~

Verified in this workspace: 22 passed, with one deprecation warning from Jupyter paths. The Spark test requires local JVM socket access; restricted sandboxes may need permission for the local Py4J connection.

## Repository structure

~~~text
data/                 source-data instructions; raw and processed data are ignored
dashboards/tableau/   aggregate CSVs, SQL, manifest and Tableau build guide
docs/                 architecture and milestone guides
pyspark/              Spark feature pipeline
reports/              quality, BigQuery, threshold and test results
scripts/              BigQuery, Spark and Tableau export runners
sql/                  schema, quality checks and ten analyses
src/                  ingestion, validation and risk-rule modules
tests/                Python, SQL and Spark tests
~~~

Raw data, credentials and the virtual environment are excluded by `.gitignore`. No Git remote is configured in this workspace; pushing or publishing repository changes remains a separate user action.

## Limitations and next work

PaySim is synthetic. Amount units are dataset units, step values represent simulated hours, and order within a step is unknown. The 1% review cap is a project assumption. Full-test rule performance is not production performance. The Tableau workbook still needs to be created and published; the broader project still needs final repository hosting and any later milestones in the project plan.

AI tools assisted with development. The SQL, code, metrics and documented decisions are available for review and should be understood before presenting the project.
