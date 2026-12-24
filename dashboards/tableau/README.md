# Tableau Public handoff

## Milestone 7 scope

The analysis is complete and the Tableau data package is ready. Tableau is not installed or connected in this workspace, so no workbook has been built or published. This guide provides the exported files, workbook structure, calculated fields and publishing steps for Tableau Public.

All CSVs in `data/` are aggregated. No origin or destination account IDs are included. The one-row KPI file combines full-dataset totals with test-split strategy results; the other tables keep their stated grain.

## Refresh the exports

The BigQuery exports in `reports/bigquery/` and the test metrics in `reports/` are the source for most dashboard tables. Refresh the origin activity aggregate with the BigQuery CLI, then rebuild the Tableau data package:

~~~powershell
$project = 'gen-lang-client-0843130047'
$sql = (Get-Content -Raw dashboards/tableau/sql/origin_activity_bands.sql).Replace('__PROJECT__', $project)
$sql | bq --project_id=$project --location=US --format=csv query --use_legacy_sql=false | Set-Content reports/bigquery/origin_activity_bands.csv -Encoding utf8
& .\.venv\Scripts\python.exe scripts/build_tableau_exports.py
~~~

The build script expects the complete table outputs in `reports/bigquery/`, plus `reports/strategy_test.csv` and `reports/review_cap_sensitivity.csv`. It writes identifier-free CSVs to `dashboards/tableau/data/` and a source-count manifest to `dashboards/tableau/export_manifest.json`.

## Data source structure

Connect each CSV as a separate Tableau text-file data source. Do not physically join tables with different grains. Use `type_risk.csv` for charts that need type-level volume and label concentration; it is already combined at one row per transaction type.

| File | Grain | Main fields |
|---|---|---|
| `executive_kpis.csv` | One row for whole-data totals and frozen test results | Transactions, fraud labels, labelled amount, test alerts, false positives, missed labels, precision, recall, F1 |
| `type_risk.csv` | One row per transaction type | Transactions, fraud labels, fraud rate, transaction share, fraud-label share |
| `amount_bands.csv` | One row per fixed amount band | Transactions, labels, fraud rate, labelled amount |
| `amount_percentile.csv` | One row per type and p99 side | Type, p99, above-p99 flag, counts and rate |
| `daily_trends.csv` | One row per simulated day | Transactions, labels, fraud rate, labelled amount |
| `origin_activity_bands.csv` | One row per origin activity band | Account count, transactions, transaction share, average transactions per origin |
| `prior_activity.csv` | One row per type and recent-history indicator | Counts and label rate |
| `balance_diagnostics.csv` | One row per transaction type | Origin and destination mismatch counts and denominators |
| `hourly_gaps.csv` | One row per active-hour gap | Gap steps, active-hour pairs, later-hour transactions |
| `strategy_test.csv` | One row per frozen strategy plus simulator flag | Threshold, confusion counts, precision, recall, F1, false-positive rate |
| `review_cap_sensitivity.csv` | One row per validation cap and strategy | Validation cap, threshold, test alert rate, test confusion counts and metrics |
| `risk_concentration.csv` | One row per transaction type | Volume share, label share and fraud rate; retained for an independent check of `type_risk.csv` |

## Calculated fields

Use these fields when a chart needs a rate from counts instead of an already-calculated rate column:

- **Fraud Label Rate:** `SUM([fraud_labels]) / SUM([transactions])`
- **Fraud Label Share:** `SUM([fraud_labels]) / TOTAL(SUM([fraud_labels]))`
- **Test Alert Rate:** `SUM([alerts]) / SUM([rows])`
- **False Positive Share of Alerts:** `SUM([fp]) / SUM([alerts])`
- **Missed Label Share:** `SUM([fn]) / SUM([tp] + [fn])`
- **Weighted Mean Gap:** `SUM([gap_steps] * [active_hour_pairs]) / SUM([active_hour_pairs])`
- **Origin Mismatch Rate:** `SUM([origin_mismatches]) / SUM([transactions])`
- **Destination Mismatch Rate:** `SUM([destination_mismatches]) / SUM([destination_checked])`

Format rate fields as percentages with one decimal place, except very small fraud rates which should use two or three decimals. Keep undefined precision blank when a strategy generates no alerts. Do not average already-aggregated percentages across rows when counts are available; recompute from summed numerators and denominators.

## Workbook and dashboard layout

Use a restrained navy, slate and teal palette. Use amber for review alerts and muted red only for missed labels. Keep titles explicit about the synthetic labels and the test split. Use a 1200 × 800 fixed dashboard size and place the project limitation in a small footer on every dashboard.

### Dashboard 1 — Executive Risk Overview

- Top row: total transactions, fraud labels, fraud-label rate, and labelled amount from `executive_kpis.csv`.
- Middle left: labelled amount by `transaction_type` from `type_risk.csv`.
- Middle right: fraud-label share by transaction type, with transaction share in tooltip.
- Bottom row: test amount-rule alerts, alert rate, precision, recall, false positives and missed labels.
- Add a note: counts cover the full synthetic dataset; strategy metrics cover only test steps 595 onward.

### Dashboard 2 — Transaction Risk Patterns

- Fraud-label rate and volume by transaction type from `type_risk.csv`.
- Bar chart of fraud-label rate by amount band, with transaction count in tooltip.
- Line chart of daily transactions and labelled fraud rate from `daily_trends.csv`; use dual axes only if clearly labelled.
- Bar chart of origin activity bands from `origin_activity_bands.csv`; show both origin count and transaction share.
- Add a simulated-day range filter to the time-series worksheet. Apply type filters only to worksheets backed by `type_risk.csv` or other matching type-level sources.

### Dashboard 3 — Detection Performance

- Strategy comparison table with alerts, TP, FP, FN, precision, recall, F1 and false-positive rate from `strategy_test.csv`.
- Confusion-count bars for TP, FP and FN. Keep TN in the table because its scale dominates a chart.
- Threshold sensitivity plot from `review_cap_sensitivity.csv`: validation cap on the x-axis, test recall and test alert rate in separate labelled panes, strategy as colour.
- Highlight the frozen 1% validation-cap result. Do not imply that caps are observed operational capacity.

### Dashboard 4 — Analytical Investigation

- Prior-history label rate by type from `prior_activity.csv`.
- Origin and destination balance mismatch rates from `balance_diagnostics.csv`, with denominators in tooltips.
- Active-hour gap distribution from `hourly_gaps.csv` using weighted bars by active-hour pairs.
- Above-p99 versus at-or-below-p99 label rate by type from `amount_percentile.csv`.
- Origin activity distribution from `origin_activity_bands.csv`. It contains aggregates only; do not add account identifiers.

## Filters and tooltips

- Provide transaction type filters on type-level sheets, amount band filters on the amount sheet, and simulated-day range filters on the time series.
- Use dashboard actions only between worksheets with matching fields and compatible grains. Avoid linking the executive KPI card to row-level charts through an accidental many-to-many join.
- Show counts and denominators in tooltips, not just percentages. For the strategy charts, identify the test split and show TP, FP and FN.
- Label the step axis as simulated days or steps. PaySim does not provide calendar dates.

## Publishing to Tableau Public

1. Open Tableau Public and sign in. Create a workbook and connect to the CSVs in `data/`.
2. Build and review the worksheets and four dashboards above. Check that all rates use the intended denominators and that the test metrics remain separate from full-period descriptive summaries.
3. Save to Tableau Public only after reviewing the workbook contents. Publishing makes the workbook and its included data publicly accessible.
4. Add the published workbook link and screenshots to the project README after publication. Do not add raw account identifiers, credentials or local paths to the public workbook.

## Findings suitable for dashboard annotations

- `CASH_OUT` is 35.2% of transactions and 50.1% of synthetic fraud labels; `TRANSFER` is 8.4% of transactions and 49.9% of labels. Their within-type label rates differ: 0.184% for `CASH_OUT` and 0.769% for `TRANSFER`.
- The amount band above 1 million contains 2.1% of transactions and 32.9% of labels, with a 2.07% label rate. Amount alone is not proof of fraud.
- On the untouched test split, the frozen amount threshold flagged 1,127 transactions, caught 401 of 1,654 labels and produced 726 false positives. Its recall was 24.2%; most alerts were not labelled fraudulent.

These findings describe synthetic labels and the selected time split. They are not claims about actual financial crime or expected production performance.
