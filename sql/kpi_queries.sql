-- QUERY: Executive KPI Summary
SELECT * FROM vw_executive_kpis;
-- QUERY: Monthly KPI Trend
SELECT period, net_revenue, gross_profit, operating_expense, net_profit, net_margin_pct, SUM(net_revenue) OVER (ORDER BY period) AS running_revenue FROM vw_monthly_financial_summary ORDER BY period;
