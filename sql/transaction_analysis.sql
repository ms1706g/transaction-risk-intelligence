-- Question 1: Where are synthetic fraud labels concentrated by transaction type?
-- Output: counts and label rates by type. Compare rates with volume in mind.
SELECT transaction_type, COUNT(*) AS transactions,
  COUNTIF(fraud_label = 1) AS fraud_labels,
  SAFE_DIVIDE(COUNTIF(fraud_label = 1), COUNT(*)) AS fraud_rate
FROM `__PROJECT__.risk_analytics.transactions`
GROUP BY transaction_type
ORDER BY fraud_rate DESC;
