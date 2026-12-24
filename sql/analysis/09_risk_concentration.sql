-- Question 9: Which types account for the largest share of synthetic fraud labels?
-- Output: transaction share and label share. Concentration can differ from within-type rate.
WITH totals AS (
  SELECT transaction_type, COUNT(*) AS transactions, COUNTIF(fraud_label = 1) AS fraud_labels
  FROM `__PROJECT__.risk_analytics.transactions` GROUP BY transaction_type
)
SELECT *, SAFE_DIVIDE(transactions, SUM(transactions) OVER ()) AS transaction_share,
  SAFE_DIVIDE(fraud_labels, SUM(fraud_labels) OVER ()) AS fraud_label_share,
  SAFE_DIVIDE(fraud_labels, transactions) AS fraud_rate
FROM totals ORDER BY fraud_label_share DESC;
