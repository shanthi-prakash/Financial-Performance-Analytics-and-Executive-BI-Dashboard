-- QUERY: Rolling Three Month Revenue
WITH m AS (SELECT period, SUM(net_revenue) revenue FROM fact_financial_transactions GROUP BY period) SELECT period, revenue, AVG(revenue) OVER (ORDER BY period ROWS BETWEEN 2 PRECEDING AND CURRENT ROW) rolling_3_month_average, SUM(revenue) OVER (ORDER BY period ROWS BETWEEN 11 PRECEDING AND CURRENT ROW) rolling_12_month_total FROM m;
-- QUERY: Top 80 Percent Profit Products
WITH p AS (SELECT product_name, net_profit FROM vw_product_profitability), ranked AS (SELECT product_name, net_profit, SUM(net_profit) OVER (ORDER BY net_profit DESC) cumulative_profit, SUM(net_profit) OVER () total_profit FROM p) SELECT product_name, net_profit, cumulative_profit/NULLIF(total_profit,0)*100 cumulative_profit_pct FROM ranked WHERE cumulative_profit/NULLIF(total_profit,0) <= .80 ORDER BY net_profit DESC;
-- QUERY: Region Profitability Ranking
SELECT region, net_revenue, net_profit, net_margin_pct, RANK() OVER (ORDER BY net_profit DESC) profit_rank FROM vw_region_performance;
-- QUERY: Year To Date Comparisons
WITH m AS (SELECT year, month, period, SUM(net_revenue) revenue, SUM(net_profit) profit FROM fact_financial_transactions GROUP BY year, month, period) SELECT year, month, period, SUM(revenue) OVER (PARTITION BY year ORDER BY month) ytd_revenue, SUM(profit) OVER (PARTITION BY year ORDER BY month) ytd_profit FROM m;
