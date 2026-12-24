-- Aggregated origin activity distribution for Tableau; exposes no account IDs.
WITH origin_activity AS (
  SELECT origin_id, COUNT(*) AS transaction_count
  FROM `__PROJECT__.risk_analytics.transactions`
  GROUP BY origin_id
), bands AS (
  SELECT
    CASE
      WHEN transaction_count = 1 THEN '01: 1 transaction'
      WHEN transaction_count <= 5 THEN '02: 2–5 transactions'
      WHEN transaction_count <= 10 THEN '03: 6–10 transactions'
      ELSE '04: 11+ transactions'
    END AS activity_band,
    transaction_count
  FROM origin_activity
)
SELECT activity_band,
  COUNT(*) AS origin_accounts,
  SUM(transaction_count) AS transactions,
  SAFE_DIVIDE(SUM(transaction_count), (SELECT COUNT(*) FROM `__PROJECT__.risk_analytics.transactions`)) AS transaction_share,
  SAFE_DIVIDE(SUM(transaction_count), COUNT(*)) AS average_transactions_per_origin
FROM bands
GROUP BY activity_band
ORDER BY activity_band;
