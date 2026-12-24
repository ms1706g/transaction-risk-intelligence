-- Question 8: How do volume and label rates change across 24-step periods?
-- Output: one row per simulated day. Steps have no supplied calendar timestamps.
SELECT DIV(step - 1, 24) + 1 AS simulated_day,
  COUNT(*) AS transactions, COUNTIF(fraud_label = 1) AS fraud_labels,
  SAFE_DIVIDE(COUNTIF(fraud_label = 1), COUNT(*)) AS fraud_rate,
  SUM(IF(fraud_label = 1, amount, 0)) AS labelled_amount
FROM `__PROJECT__.risk_analytics.transactions`
GROUP BY simulated_day ORDER BY simulated_day;
