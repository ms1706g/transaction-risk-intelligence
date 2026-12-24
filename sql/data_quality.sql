-- Question: Does the loaded table match the expected basic structure?
-- Output: one row of quality counts. Compare row and label counts to the Spark report.
SELECT
  COUNT(*) AS transactions,
  COUNTIF(fraud_label = 1) AS fraud_labels,
  COUNTIF(fraud_label NOT IN (0, 1) OR fraud_label IS NULL) AS invalid_labels,
  COUNTIF(simulator_flag NOT IN (0, 1) OR simulator_flag IS NULL) AS invalid_flags,
  COUNTIF(amount IS NULL OR amount < 0 OR IS_NAN(amount) OR IS_INF(amount)) AS invalid_amounts,
  COUNTIF(origin_id IS NULL OR destination_id IS NULL) AS missing_identifiers,
  MIN(step) AS first_step,
  MAX(step) AS last_step
FROM `__PROJECT__.risk_analytics.transactions`;
