-- Question 3: How concentrated is transaction volume among origins?
-- Output: 100 most active origins. Counts describe the full period and are retrospective.
SELECT origin_id, COUNT(*) AS transactions, COUNT(DISTINCT step) AS active_steps,
  SUM(amount) AS total_amount, COUNTIF(fraud_label = 1) AS fraud_labels
FROM `__PROJECT__.risk_analytics.transactions`
GROUP BY origin_id
HAVING COUNT(*) > 1
ORDER BY transactions DESC, origin_id
LIMIT 100;
