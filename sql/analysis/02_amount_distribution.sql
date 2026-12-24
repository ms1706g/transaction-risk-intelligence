-- Question 2: How do label rates vary across fixed amount bands?
-- Bands are descriptive local-currency ranges, not calibrated alert thresholds.
-- Output: counts and amounts per band. Small bands may have unstable rates.
WITH banded AS (
  SELECT *, CASE
    WHEN amount < 1000 THEN '01: <1k'
    WHEN amount < 10000 THEN '02: 1k-<10k'
    WHEN amount < 100000 THEN '03: 10k-<100k'
    WHEN amount < 1000000 THEN '04: 100k-<1m'
    ELSE '05: 1m+'
  END AS amount_band
  FROM `__PROJECT__.risk_analytics.transactions`
)
SELECT amount_band, COUNT(*) AS transactions, COUNTIF(fraud_label = 1) AS fraud_labels,
  SAFE_DIVIDE(COUNTIF(fraud_label = 1), COUNT(*)) AS fraud_rate,
  SUM(IF(fraud_label = 1, amount, 0)) AS labelled_amount
FROM banded GROUP BY amount_band ORDER BY amount_band;
