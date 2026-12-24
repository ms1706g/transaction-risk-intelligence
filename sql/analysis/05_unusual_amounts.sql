-- Question 5: How do high amounts compare with the type-specific distribution?
-- Output: label rates above and below the approximate full-period 99th percentile.
-- This retrospective benchmark is exploratory and must not be used to tune holdout rules.
WITH cutoffs AS (
  SELECT transaction_type, APPROX_QUANTILES(amount, 100)[OFFSET(99)] AS p99
  FROM `__PROJECT__.risk_analytics.transactions`
  GROUP BY transaction_type
)
SELECT t.transaction_type, c.p99, t.amount > c.p99 AS above_p99,
  COUNT(*) AS transactions, COUNTIF(t.fraud_label = 1) AS fraud_labels,
  SAFE_DIVIDE(COUNTIF(t.fraud_label = 1), COUNT(*)) AS fraud_rate
FROM `__PROJECT__.risk_analytics.transactions` t
JOIN cutoffs c USING (transaction_type)
GROUP BY t.transaction_type, c.p99, above_p99
ORDER BY t.transaction_type, above_p99;
