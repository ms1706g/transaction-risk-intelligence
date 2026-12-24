-- Question 6: How does prior activity relate to amount deviation?
-- Output: history availability and average ratios by type. Null ratios lack a usable baseline.
SELECT transaction_type,
  COUNT(*) AS transactions,
  COUNTIF(prior_24h_count > 0) AS with_recent_history,
  COUNTIF(amount_to_prior_avg IS NOT NULL) AS with_ratio,
  AVG(amount_to_prior_avg) AS mean_amount_ratio,
  COUNTIF(fraud_label = 1 AND amount_to_prior_avg IS NOT NULL) AS labelled_with_ratio
FROM `__PROJECT__.risk_analytics.transactions`
GROUP BY transaction_type ORDER BY transaction_type;
