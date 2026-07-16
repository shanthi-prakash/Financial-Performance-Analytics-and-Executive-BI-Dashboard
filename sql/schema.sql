PRAGMA foreign_keys = ON;
DROP VIEW IF EXISTS vw_forecast_accuracy;
DROP VIEW IF EXISTS vw_executive_kpis;
DROP VIEW IF EXISTS vw_product_profitability;
DROP VIEW IF EXISTS vw_department_expenses;
DROP VIEW IF EXISTS vw_region_performance;
DROP VIEW IF EXISTS vw_budget_vs_actual;
DROP VIEW IF EXISTS vw_monthly_financial_summary;
DROP TABLE IF EXISTS fact_operating_expenses;
DROP TABLE IF EXISTS fact_forecast;
DROP TABLE IF EXISTS fact_budget;
DROP TABLE IF EXISTS fact_financial_transactions;
DROP TABLE IF EXISTS dim_product;
DROP TABLE IF EXISTS dim_business_unit;
DROP TABLE IF EXISTS dim_department;
DROP TABLE IF EXISTS dim_region;
DROP TABLE IF EXISTS dim_date;
CREATE TABLE dim_date (date_key INTEGER PRIMARY KEY, date TEXT NOT NULL, period TEXT NOT NULL, month INTEGER, month_name TEXT, quarter INTEGER, year INTEGER, fiscal_year INTEGER);
CREATE TABLE dim_region (region_id INTEGER PRIMARY KEY, region TEXT NOT NULL, description TEXT, state_market TEXT);
CREATE TABLE dim_department (department_id INTEGER PRIMARY KEY, department TEXT NOT NULL, cost_behavior TEXT, description TEXT);
CREATE TABLE dim_business_unit (business_unit_id INTEGER PRIMARY KEY, business_unit TEXT NOT NULL, description TEXT);
CREATE TABLE dim_product (product_id INTEGER PRIMARY KEY, product_name TEXT NOT NULL, category TEXT NOT NULL, standard_unit_price REAL, standard_cogs_pct REAL, active_flag INTEGER);
CREATE TABLE fact_financial_transactions (transaction_id INTEGER PRIMARY KEY, transaction_date TEXT, date_key INTEGER, period TEXT, month INTEGER, quarter INTEGER, year INTEGER, region_id INTEGER, state_market TEXT, department_id INTEGER, business_unit_id INTEGER, product_id INTEGER, units_sold INTEGER, unit_price REAL, discount_amount REAL, gross_revenue REAL, net_revenue REAL, cost_of_goods_sold REAL, gross_profit REAL, operating_expense REAL, depreciation REAL, interest_expense REAL, tax_expense REAL, net_profit REAL, currency TEXT, transaction_status TEXT);
CREATE TABLE fact_budget (period TEXT, date_key INTEGER, region_id INTEGER, department_id INTEGER, business_unit_id INTEGER, revenue_budget REAL, expense_budget REAL, profit_budget REAL);
CREATE TABLE fact_forecast (period TEXT, date_key INTEGER, region_id INTEGER, department_id INTEGER, business_unit_id INTEGER, revenue_forecast REAL, expense_forecast REAL, profit_forecast REAL);
CREATE TABLE fact_operating_expenses (period TEXT, date_key INTEGER, region_id INTEGER, department_id INTEGER, business_unit_id INTEGER, operating_expense REAL, fixed_expense REAL, variable_expense REAL, expense_type TEXT);
CREATE INDEX idx_fact_period ON fact_financial_transactions(period);
CREATE INDEX idx_fact_region ON fact_financial_transactions(region_id);
CREATE INDEX idx_fact_product ON fact_financial_transactions(product_id);
CREATE VIEW vw_monthly_financial_summary AS SELECT period, year, quarter, month, SUM(net_revenue) net_revenue, SUM(gross_profit) gross_profit, SUM(operating_expense) operating_expense, SUM(net_profit) net_profit, SUM(net_profit)/NULLIF(SUM(net_revenue),0)*100 net_margin_pct FROM fact_financial_transactions GROUP BY period, year, quarter, month;
CREATE VIEW vw_budget_vs_actual AS
WITH actuals AS (
    SELECT period, region_id, department_id, business_unit_id,
           SUM(net_revenue) actual_revenue,
           SUM(operating_expense) actual_expense,
           SUM(net_profit) actual_profit
    FROM fact_financial_transactions
    GROUP BY period, region_id, department_id, business_unit_id
)
SELECT b.period, r.region, d.department, bu.business_unit,
       COALESCE(a.actual_revenue, 0) actual_revenue,
       SUM(b.revenue_budget) revenue_budget,
       COALESCE(a.actual_expense, 0) actual_expense,
       SUM(b.expense_budget) expense_budget,
       COALESCE(a.actual_profit, 0) actual_profit,
       SUM(b.profit_budget) profit_budget
FROM fact_budget b
JOIN dim_region r ON b.region_id=r.region_id
JOIN dim_department d ON b.department_id=d.department_id
JOIN dim_business_unit bu ON b.business_unit_id=bu.business_unit_id
LEFT JOIN actuals a ON a.period=b.period AND a.region_id=b.region_id AND a.department_id=b.department_id AND a.business_unit_id=b.business_unit_id
GROUP BY b.period,r.region,d.department,bu.business_unit,a.actual_revenue,a.actual_expense,a.actual_profit;
CREATE VIEW vw_region_performance AS SELECT r.region, SUM(t.net_revenue) net_revenue, SUM(t.gross_profit) gross_profit, SUM(t.net_profit) net_profit, SUM(t.net_profit)/NULLIF(SUM(t.net_revenue),0)*100 net_margin_pct FROM fact_financial_transactions t JOIN dim_region r ON t.region_id=r.region_id GROUP BY r.region;
CREATE VIEW vw_department_expenses AS SELECT d.department, SUM(t.operating_expense) operating_expense, SUM(t.operating_expense)/NULLIF((SELECT SUM(operating_expense) FROM fact_financial_transactions),0)*100 expense_contribution_pct FROM fact_financial_transactions t JOIN dim_department d ON t.department_id=d.department_id GROUP BY d.department;
CREATE VIEW vw_product_profitability AS SELECT p.product_name, p.category, SUM(t.net_revenue) net_revenue, SUM(t.net_profit) net_profit, SUM(t.net_profit)/NULLIF(SUM(t.net_revenue),0)*100 net_margin_pct FROM fact_financial_transactions t JOIN dim_product p ON t.product_id=p.product_id GROUP BY p.product_name,p.category;
CREATE VIEW vw_executive_kpis AS SELECT SUM(net_revenue) net_revenue, SUM(gross_profit) gross_profit, SUM(net_profit) net_profit, SUM(gross_profit)/NULLIF(SUM(net_revenue),0)*100 gross_margin_pct, SUM(net_profit)/NULLIF(SUM(net_revenue),0)*100 net_margin_pct, SUM(net_profit+interest_expense+tax_expense+depreciation) ebitda FROM fact_financial_transactions;
CREATE VIEW vw_forecast_accuracy AS
WITH actuals AS (
    SELECT period, region_id, department_id, business_unit_id,
           SUM(net_revenue) actual_revenue
    FROM fact_financial_transactions
    GROUP BY period, region_id, department_id, business_unit_id
)
SELECT f.period,
       SUM(COALESCE(a.actual_revenue, 0)) actual_revenue,
       SUM(f.revenue_forecast) revenue_forecast,
       100 - ABS(SUM(COALESCE(a.actual_revenue, 0))-SUM(f.revenue_forecast))/NULLIF(SUM(COALESCE(a.actual_revenue, 0)),0)*100 forecast_accuracy_pct
FROM fact_forecast f
LEFT JOIN actuals a ON a.period=f.period AND a.region_id=f.region_id AND a.department_id=f.department_id AND a.business_unit_id=f.business_unit_id
GROUP BY f.period;
