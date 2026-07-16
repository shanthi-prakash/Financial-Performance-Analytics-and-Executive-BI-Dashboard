# Data Dictionary

Tables: dim_date, dim_region, dim_department, dim_business_unit, dim_product, fact_financial_transactions, fact_budget, fact_forecast, fact_operating_expenses.

Each dimension uses a non-null integer primary key. Fact tables include matching foreign keys, monthly periods, and decimal-compatible financial measures. Key transaction columns include transaction_id, transaction_date, date_key, month, quarter, year, region_id, department_id, business_unit_id, product_id, units_sold, unit_price, discount_amount, gross_revenue, net_revenue, cost_of_goods_sold, gross_profit, operating_expense, depreciation, interest_expense, tax_expense, net_profit, currency, and transaction_status.
