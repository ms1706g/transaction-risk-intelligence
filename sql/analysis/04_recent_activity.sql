-- Question 4: How often does an origin have activity in the preceding 24 steps?
-- Spark features exclude the current step. Output: activity bands by type.
-- Compare label rates cautiously when a band has few transactions.
WITH activity AS (
  SELECT transaction_type, fraud_label,
    CASE WHEN prior_24h_count = 0 THEN '0'
         WHEN prior_24h_count = 1 THEN '1'
         ELSE '2+' END AS prior_activity
  FROM `__PROJECT__.risk_analytics.transactions`
)
SELECT transaction_type, prior_activity, COUNT(*) AS transactions,
  COUNTIF(fraud_label = 1) AS fraud_labels,
  SAFE_DIVIDE(COUNTIF(fraud_label = 1), COUNT(*)) AS fraud_rate
FROM activity GROUP BY transaction_type, prior_activity
ORDER BY transaction_type, prior_activity;
