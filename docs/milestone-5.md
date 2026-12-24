# Milestone 5 — Explainable risk rules

## Rule design

The rule engine uses features available at transaction time. Prior activity covers strictly earlier hourly steps. It excludes post-transaction balances, which failed the earlier consistency checks. It also excludes transaction type because the synthetic fraud labels occur only in TRANSFER and CASH_OUT, which would make type a strong simulator shortcut.

| Strategy | Rule |
|---|---|
| A — amount | Current amount is at or above a training amount percentile |
| B — frequency | At least the selected number of transactions in the previous 24 steps |
| C — behaviour | Current amount is at or above the selected multiple of its prior 24-step origin average |
| D — combined | At least the selected number of the A, B and C signals fire |

The behaviour signal is not a machine learning score. Missing or zero prior averages produce no ratio signal.

## Split and selection

Steps 1–520 are training, 521–594 are validation, and 595 onward are reserved for final testing. Training data sets candidate amount percentiles 99, 99.5 and 99.9 and ratio percentiles 95, 99 and 99.5. Frequency candidates are 1, 2, 3, 5 and 10 prior transactions. Validation labels select a threshold that maximizes recall under an illustrative review cap of 1% of validation transactions. Ties prefer higher precision, fewer alerts and then the higher threshold. A no-alert option is available.

The 1% cap is an explicit project scenario. It is not based on a company review capacity or an industry benchmark. Milestone 6 reports sensitivity to other caps. The threshold script scans only training and validation labels and records that test labels were not read; test results are evaluated separately after thresholds are frozen.

## Validation findings

The full data run produced 6,082,007 training rows and 157,033 validation rows, including 778 fraud labels in validation.

- Strategy A selected an amount threshold of 1,620,119.14 dataset units. It flagged 1,404 validation transactions, caught 155 labels and missed 623. Precision was 11.0%, recall 19.9%, F1 14.2%, and false-positive rate 0.80%. Of the alerts, 1,249 were legitimate transactions by the synthetic label.
- Strategies B and C selected no alerts under the stated validation objective. At the reviewed candidates, neither improved recall within the 1% cap.
- Strategy D selected a score threshold of one signal and matched the amount rule's validation results. The frequency and behaviour signals did not improve the selected validation operating point.
- The existing simulator flag caught two validation labels with no false positives. Its validation recall was 0.26%, which shows the detection coverage trade-off in this period.

These figures describe the validation split and guide threshold choice. They do not represent final test performance or real-world fraud detection.

## Run and outputs

Run from the repository root with the project environment.

~~~powershell
& .\.venv\Scripts\python.exe -m src.risk_rules.thresholds --input 'D:\TransactionRiskIntelligence-Spark\parquet'
& .\.venv\Scripts\python.exe -m pytest tests/test_risk_thresholds.py -q
~~~

The command writes [risk_thresholds.json](../reports/risk_thresholds.json) and [strategy_validation.csv](../reports/strategy_validation.csv). It refuses to replace either file. Select new paths or inspect existing reports before rerunning.

The Python module exposes `apply_strategies` for applying frozen thresholds to another time slice without consulting its labels. Milestone 6 applied the frozen thresholds to untouched test steps and measured sensitivity to other validation review caps; see the [Milestone 6 guide](milestone-6.md).
