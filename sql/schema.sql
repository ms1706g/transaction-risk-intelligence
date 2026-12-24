-- Run after loading the Spark Parquet parts into transactions_raw.
-- The view standardizes names while preserving the source values and hourly steps.
CREATE OR REPLACE VIEW `__PROJECT__.risk_analytics.transactions` AS
SELECT
  step,
  `type` AS transaction_type,
  amount,
  nameOrig AS origin_id,
  nameDest AS destination_id,
  oldbalanceOrg AS origin_balance_before,
  newbalanceOrig AS origin_balance_after,
  oldbalanceDest AS destination_balance_before,
  newbalanceDest AS destination_balance_after,
  isFraud AS fraud_label,
  isFlaggedFraud AS simulator_flag,
  prior_24h_count,
  prior_24h_amount,
  prior_all_count,
  prior_24h_avg_amount,
  amount_to_prior_avg
FROM `__PROJECT__.risk_analytics.transactions_raw`;
