-- Question 7: How often do balances differ from assumed movement equations?
-- Output: diagnostic counts by type. Post-transaction balances are excluded from initial scoring.
WITH checks AS (
  SELECT transaction_type,
    ABS(origin_balance_after - (origin_balance_before +
      IF(transaction_type = 'CASH_IN', amount, -amount))) > 0.01 AS origin_mismatch,
    IF(transaction_type IN ('TRANSFER', 'CASH_OUT'),
      ABS(destination_balance_after - (destination_balance_before + amount)) > 0.01,
      NULL) AS destination_mismatch
  FROM `__PROJECT__.risk_analytics.transactions`
)
SELECT transaction_type, COUNT(*) AS transactions,
  COUNTIF(origin_mismatch) AS origin_mismatches,
  COUNT(destination_mismatch) AS destination_checked,
  COUNTIF(destination_mismatch) AS destination_mismatches
FROM checks GROUP BY transaction_type ORDER BY transaction_type;
