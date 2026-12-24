# Milestone 6 — Test evaluation and review-cap sensitivity

## Evaluation boundary

Milestone 5 froze thresholds using training steps 1–520 and validation steps 521–594. This evaluation applies those thresholds to the untouched test period, steps 595 onward. Test labels are used only to calculate final metrics, after the thresholds are selected. Review-cap sensitivity scenarios also select thresholds from training and validation only before evaluating the test slice.

The test period contains 123,580 transactions and 1,654 synthetic fraud labels.

## Frozen 1% validation-cap thresholds on test

| Strategy | Threshold | Alerts | TP | FP | FN | Precision | Recall | F1 | False-positive rate |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Amount | 1,620,119.14 | 1,127 | 401 | 726 | 1,253 | 35.6% | 24.2% | 28.8% | 0.60% |
| Frequency | none | 0 | 0 | 0 | 1,654 | undefined | 0.0% | 0.0% | 0.0% |
| Behaviour | none | 0 | 0 | 0 | 1,654 | undefined | 0.0% | 0.0% | 0.0% |
| Combined | 1 signal | 1,127 | 401 | 726 | 1,253 | 35.6% | 24.2% | 28.8% | 0.60% |
| Existing simulator flag | — | 8 | 8 | 0 | 1,646 | 100.0% | 0.48% | 0.96% | 0.0% |

The frozen amount rule and combined rule match because frequency and behaviour selected no alerts on validation. The amount rule flagged 0.91% of test transactions and missed most labelled fraud; its higher test precision than validation is a property of this synthetic test period, not a deployment guarantee.

## Review-cap sensitivity

The illustrative validation caps tested were 0.5%, 1%, 2% and 5%. At 0.5%, training/validation selected an amount threshold of 2,436,042.91; it produced 749 test alerts, 299 true positives and 450 false positives (18.1% recall, 39.9% precision). At 1%, 2% and 5%, the candidate thresholds and tie-break selected the same amount threshold, 1,620,119.14, and the same test results shown above. The strategy candidates are discrete, so a larger cap did not force a lower threshold.

## Outputs and reproducibility

- [Frozen-threshold test metrics](../reports/strategy_test.csv)
- [Review-cap sensitivity results](../reports/review_cap_sensitivity.csv)
- [Evaluation details and selected thresholds](../reports/test_evaluation.json)

Recreate the outputs from the repository root:

~~~powershell
& .\.venv\Scripts\python.exe -m src.risk_rules.evaluate_test --input 'D:\TransactionRiskIntelligence-Spark\parquet'
~~~

The script refuses to overwrite existing output files. In this completed workspace, use alternate paths to repeat the evaluation:

~~~powershell
& .\.venv\Scripts\python.exe -m src.risk_rules.evaluate_test --input 'D:\TransactionRiskIntelligence-Spark\parquet' --test-output reports/strategy_test_rerun.csv --sensitivity-output reports/review_cap_sensitivity_rerun.csv --json-output reports/test_evaluation_rerun.json
~~~

These metrics evaluate rules against PaySim's synthetic labels only. The review caps are project scenarios, not an operational review capacity or industry benchmark. The simulator flag has very low test recall despite no false positives in this slice.
