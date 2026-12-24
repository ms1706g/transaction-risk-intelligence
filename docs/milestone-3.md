# Milestone 3 — Spark processing

## What was built

The Spark job reads the validated CSV with an explicit schema, builds origin-account history features, writes typed Parquet, and produces transaction-type summaries. The full PaySim run completed locally using 16 origin buckets.

## Feature definitions

| Feature | Meaning |
|---|---|
| prior_24h_count | Transactions from the same origin in steps t−24 through t−1 |
| prior_24h_amount | Sum of their amounts |
| prior_all_count | Transactions from the same origin in all earlier steps |
| prior_24h_avg_amount | Prior amount divided by prior count, or null when no history exists |
| amount_to_prior_avg | Current amount divided by the prior average, or null when the average is absent or zero |

The job first groups by origin and step, applies Spark windows, then joins the history back to the original rows. Transactions in the same step share the same prior history because their order is unknown. Both simulator labels remain available for later evaluation and never enter the history calculations.

The input schema uses integer steps and flags, strings for identifiers and type, and double precision for amounts and balances. Floating-point values are suitable for these exploratory features. Any future accounting use would require a deliberate decimal precision policy.

## Execution

Prerequisites include Python 3.12, Java 21, and the packages in requirements.txt. A normal installation uses a virtual environment and pip. PySpark is a large package and installation can require substantially more temporary disk space than its installed size.

On Windows, the provided launcher uses short paths where available and streams Spark output through PyArrow to avoid the Hadoop winutils requirement for local writes. The Spark Java gateway needs loopback communication. Run from the repository root.

~~~powershell
& .\scripts\run-spark-windows.ps1 -InputCsv data/processed/transactions_clean.csv -OutputDirectory data/processed/spark-check-new -MaxStep 24
& .\.venv\Scripts\python.exe -m src.validation.verify_features --input data/processed/spark-check-new
~~~

The full run used this command after creating a new project-specific directory on D:.

~~~powershell
& .\scripts\run-spark-windows.ps1 -InputCsv data/processed/transactions_clean.csv -OutputDirectory 'D:\TransactionRiskIntelligence-Spark\parquet' -ScratchDirectory 'D:\TransactionRiskIntelligence-Spark\scratch' -Full -Buckets 16
& .\.venv\Scripts\python.exe -m src.validation.verify_features --input 'D:\TransactionRiskIntelligence-Spark\parquet'
~~~

Use a fresh output directory for another run. The job refuses to replace an existing output. After an interrupted run, the directory can contain incomplete parts. A successful run also produces the adjacent output-name summary JSON.

On systems with working Hadoop local filesystem support, the native Spark writer is available.

~~~text
python pyspark/transaction_processing.py --input data/processed/transactions_clean.csv --output data/processed/spark-native-new
~~~

## Results

The full export contains 6,362,620 rows in 16 Parquet parts, about 320 MB total. Per-type transaction and fraud-label counts match the Milestone 2 profile. See [full summary](../reports/spark_full_summary.json) and [feature validation](../reports/spark_feature_validation.json).

The independent validator checked 3,202 transactions across 1,600 origins. It recalculated the history features from the Parquet rows. The full summary records 1,105 transactions with prior activity in the preceding 24 steps, so this signal is sparse in PaySim.

Run the optional Spark tests with loopback access enabled.

~~~powershell
& .\scripts\run-spark-windows.ps1 -RunTests
~~~

The Windows launcher configures Spark's environment for both processing and tests.

## Operational limits

The full run uses local Spark with two worker threads. The Windows Arrow writer streams rows through the driver, which limits throughput. Origin bucketing bounds each feature job's working set and preserves all history for an origin. It rereads the CSV for each bucket, trading I/O for lower temporary disk use. Spark's native writer is preferable where supported.

The full Parquet data is stored on D: outside Git. The workspace retains its summaries and reproducible commands. If D: is unavailable, choose a location with enough space for both output and Spark scratch files. The local environment used a checksum-verified PyPI source archive for PySpark after a standard wheel build exhausted C: space.

Before moving on, understand how the hourly grouping prevents same-step leakage, why null history ratios occur, and why the observed scarcity of prior activity may limit a frequency rule.
