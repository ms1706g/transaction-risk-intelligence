-- Question 10: How far apart are active hours for repeatedly active origins?
-- Output: hourly gap distribution. LAG and LEAD operate on unique origin-step pairs.
-- The sequence describes observed hours and cannot order events within an hour.
WITH hours AS (
  SELECT origin_id, step, COUNT(*) AS transactions
  FROM `__PROJECT__.risk_analytics.transactions`
  GROUP BY origin_id, step
), sequence AS (
  SELECT *, LAG(step) OVER (PARTITION BY origin_id ORDER BY step) AS previous_step,
    LEAD(step) OVER (PARTITION BY origin_id ORDER BY step) AS next_step,
    ROW_NUMBER() OVER (PARTITION BY origin_id ORDER BY step) AS hour_number,
    COUNT(*) OVER (PARTITION BY origin_id) AS active_hours
  FROM hours
)
SELECT step - previous_step AS gap_steps, COUNT(*) AS active_hour_pairs,
  SUM(transactions) AS transactions_at_later_hour,
  COUNTIF(next_step IS NOT NULL) AS with_next_hour
FROM sequence
WHERE hour_number > 1 AND active_hours > 1
GROUP BY gap_steps ORDER BY gap_steps;
