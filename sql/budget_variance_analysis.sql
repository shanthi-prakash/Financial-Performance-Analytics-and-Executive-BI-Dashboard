-- QUERY: Budget Versus Actual By Month
SELECT period, SUM(actual_revenue) actual_revenue, SUM(revenue_budget) revenue_budget, SUM(actual_profit) actual_profit, SUM(profit_budget) profit_budget FROM vw_budget_vs_actual GROUP BY period ORDER BY period;
-- QUERY: Budget Variance By Department
SELECT department, SUM(actual_expense) actual_expense, SUM(expense_budget) expense_budget, SUM(actual_expense)-SUM(expense_budget) expense_variance FROM vw_budget_vs_actual GROUP BY department ORDER BY expense_variance DESC;
-- QUERY: Consecutive Periods Over Budget
SELECT period, department, actual_expense, expense_budget, CASE WHEN actual_expense > expense_budget THEN 1 ELSE 0 END AS over_budget_flag FROM vw_budget_vs_actual ORDER BY department, period;
