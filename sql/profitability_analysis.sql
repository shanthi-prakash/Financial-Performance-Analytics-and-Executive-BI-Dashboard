-- QUERY: Profit By Region
SELECT * FROM vw_region_performance ORDER BY net_profit DESC;
-- QUERY: Product Margin Ranking
SELECT product_name, category, net_revenue, net_profit, net_margin_pct, RANK() OVER (ORDER BY net_margin_pct DESC) margin_rank FROM vw_product_profitability ORDER BY margin_rank;
-- QUERY: Margin Deterioration Alerts
WITH m AS (SELECT period, SUM(net_profit)/NULLIF(SUM(net_revenue),0)*100 margin FROM fact_financial_transactions GROUP BY period), c AS (SELECT period, margin, LAG(margin,3) OVER (ORDER BY period) old_margin FROM m) SELECT period, margin, old_margin, margin-old_margin AS margin_change FROM c WHERE margin-old_margin < -1.0;
