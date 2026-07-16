-- QUERY: Forecast Accuracy
SELECT * FROM vw_forecast_accuracy ORDER BY period;
-- QUERY: Forecast Bias
SELECT period, actual_revenue, revenue_forecast, revenue_forecast-actual_revenue AS forecast_bias FROM vw_forecast_accuracy ORDER BY period;
