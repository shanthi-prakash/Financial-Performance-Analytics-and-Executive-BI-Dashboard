-- QUERY: Expense By Department
SELECT * FROM vw_department_expenses ORDER BY operating_expense DESC;
-- QUERY: Expense Growth
WITH m AS (SELECT period, SUM(operating_expense) expense FROM fact_financial_transactions GROUP BY period) SELECT period, expense, (expense-LAG(expense) OVER (ORDER BY period))/NULLIF(LAG(expense) OVER (ORDER BY period),0)*100 mom_expense_growth_pct FROM m;
-- QUERY: Expense Anomaly Detection
WITH m AS (SELECT period, SUM(operating_expense) expense FROM fact_financial_transactions GROUP BY period), s AS (SELECT AVG(expense) avg_expense, sqrt(AVG(expense*expense)-AVG(expense)*AVG(expense)) sd_expense FROM m) SELECT m.period, m.expense, (m.expense-s.avg_expense)/NULLIF(s.sd_expense,0) z_score FROM m CROSS JOIN s WHERE ABS((m.expense-s.avg_expense)/NULLIF(s.sd_expense,0)) > 1.5;
