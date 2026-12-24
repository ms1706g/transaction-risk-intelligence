# Architecture and analytical plan

## Data flow

```mermaid
flowchart LR
    A[PaySim CSV] --> B[Chunked validation]
    B --> C[Clean CSV]
    B --> D[Quarantine and quality report]
    A --> E[PySpark DataFrame pipeline]
    E --> F[Prior-activity feature engineering]
    F --> G[Typed Parquet parts]
    G --> H[BigQuery transactions_raw]
    H --> I[Normalized transactions view]
    I --> J[Ten Standard SQL analyses]
    G --> K[Training and validation threshold selection]
    K --> L[Frozen rule thresholds]
    L --> M[Untouched test evaluation]
    J --> N[Aggregate Tableau exports]
    M --> N
    N --> O[Tableau Public handoff]
```

## Processing boundaries

1. Preserve the source CSV and record its SHA-256 checksum.
2. Validate in chunks. Invalid rows go to quarantine; balance mismatches are diagnostics and do not cause row removal.
3. Read source data with an explicit Spark schema. Compute account history from strictly earlier steps and write 16 Parquet hash buckets.
4. Load the Parquet parts to BigQuery `risk_analytics.transactions_raw`. A view standardizes the source column names for analytical SQL.
5. Select thresholds from training and validation only. Keep the test period isolated until rule thresholds are frozen.
6. Export aggregate Tableau tables without origin or destination identifiers.

## Data model

- `transactions_raw`: 6,362,620 source and feature rows in Parquet-derived BigQuery types.
- `transactions`: view with normalized names such as `transaction_type`, `origin_id`, `fraud_label` and balance labels.
- `reports/bigquery/`: output CSVs for the quality query and ten descriptive analyses.
- `reports/risk_thresholds.json`: thresholds and validation metrics; test labels were not read during selection.
- `reports/strategy_test.csv`: confusion metrics for frozen rules on test steps.
- `dashboards/tableau/data/`: small aggregate CSVs for dashboard sheets.

## Time and leakage controls

PaySim steps represent simulated hours and do not order transactions within the same step. The prior-activity window includes only earlier steps and covers the preceding 24 steps. `isFraud` is used as an evaluation label only; `isFlaggedFraud` is a comparator. Transaction type is excluded from the scoring rules because labels occur only in `CASH_OUT` and `TRANSFER`. Post-transaction balances are excluded because balance equations are inconsistent.

Threshold selection uses steps 1–520 for training and 521–594 for validation. Test evaluation uses steps 595 onward after thresholds are frozen. The 1% validation review cap is an explicit project scenario, not an assumed business capacity.

## Strategy comparison

The amount rule compares transaction amount to a training percentile. The frequency rule uses prior 24-step count. The behaviour rule compares amount with an origin’s prior 24-step average. The combined rule counts these three signals. Missing or zero prior averages do not trigger the behaviour rule.

The test evaluation reports TP, FP, TN, FN, precision, recall, F1, false-positive rate and alert volume. It also evaluates the simulator flag as a separate baseline. Accuracy is not used as the primary metric because the labels are rare.

## Validation and constraints

The full profile found zero invalid rows and exact duplicate rows. It found 3,779,503 origin balance mismatches and 628,237 destination mismatches among 2,770,409 checked rows. Those values are retained as diagnostic evidence; they are not treated as valid real-time risk signals.

PySpark is used directly for DataFrame cleaning, prior-history feature engineering, bucketing and summary aggregation. BigQuery SQL answers the ten documented analytical questions. Tableau exports remain aggregated and omit account IDs. PaySim is synthetic, has no reliable merchant identity or investigation outcome, and cannot establish real-world financial crime detection performance.

See [Milestone 4](milestone-4.md) for BigQuery details, [Milestone 5](milestone-5.md) for threshold selection, [Milestone 6](milestone-6.md) for test evaluation and the [Tableau handoff](../dashboards/tableau/README.md) for workbook specifications.
