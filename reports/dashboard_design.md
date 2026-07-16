# Power BI Dashboard Design

## Page 1 - Executive Overview
KPIs: Net Revenue, Gross Profit, Net Profit, Gross Margin %, Net Margin %, EBITDA, Budget Variance %, Forecast Accuracy %. Visuals: KPI cards, monthly revenue and profit trend, revenue versus budget, regional performance, and executive alert panel.

## Page 2 - Revenue Analysis
Visuals: revenue by region, business unit, category, monthly and quarterly trends, top products, and revenue growth decomposition.

## Page 3 - Profitability Analysis
Visuals: gross and net profit trends, gross margin by category, net margin by region, most and least profitable products, loss-making areas, and profit contribution Pareto chart.

## Page 4 - Expense and Budget Analysis
Visuals: department expense breakdown, budget versus actual, departments over budget, expense growth, expense-to-revenue ratio, and variance waterfall recommendation.

## Page 5 - Forecast and Scenario Analysis
Visuals: six-month revenue forecast, expense forecast, profit forecast, model error table, and base/optimistic/downside scenario design.

## Page 6 - Executive Recommendations
Show financial risks, growth opportunities, cost priorities, underperforming regions, budget-control recommendations, forecast warnings, and prioritized actions.

## Filters, Drill-through, Tooltips, and Refresh
Use year, quarter, month, region, department, business unit, and category slicers. Add drill-through from region/product visuals. Use tooltip pages for budget variance and margin definitions. Refresh by rerunning `python -m src.run_pipeline` and loading the CSVs in `data/powerbi_exports/`.

## Accessibility
Use high-contrast colors, descriptive titles, readable labels, keyboard-friendly navigation, and alt text for key visuals.
