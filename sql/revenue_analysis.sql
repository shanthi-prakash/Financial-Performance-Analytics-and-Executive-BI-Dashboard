-- QUERY: Revenue By Region
SELECT r.region, SUM(t.net_revenue) AS net_revenue, RANK() OVER (ORDER BY SUM(t.net_revenue) DESC) AS revenue_rank FROM fact_financial_transactions t JOIN dim_region r ON t.region_id=r.region_id GROUP BY r.region;
-- QUERY: YoY Revenue Growth
WITH m AS (SELECT period, year, month, SUM(net_revenue) revenue FROM fact_financial_transactions GROUP BY period, year, month) SELECT period, revenue, LAG(revenue, 12) OVER (ORDER BY period) prior_year_revenue, (revenue-LAG(revenue,12) OVER (ORDER BY period))/NULLIF(LAG(revenue,12) OVER (ORDER BY period),0)*100 yoy_growth_pct FROM m ORDER BY period;
-- QUERY: Top Products Revenue
SELECT p.product_name, p.category, SUM(t.net_revenue) net_revenue FROM fact_financial_transactions t JOIN dim_product p ON t.product_id=p.product_id GROUP BY p.product_name,p.category ORDER BY net_revenue DESC LIMIT 15;
