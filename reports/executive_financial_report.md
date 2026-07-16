# Executive Financial Report

## 1. Executive Summary
The company generated $229,846,069 in net revenue and $90,000,119 in net profit across 128,196 cleaned transactions, with a net margin of 39.2%.

## 2. Business Context
The CFO needs visibility into profitability, growth, budgets, forecasts, regions, departments, business units, products, and financial risks.

## 3. Dataset and Methodology
The pipeline generates deterministic synthetic data, validates quality issues, cleans records, loads SQLite, runs SQL analysis, creates charts, forecasts key metrics, exports Power BI-ready CSVs, and writes reports.

## 4. Financial Health Overview
Expenses are not growing faster than revenue over the latest twelve-month comparison.

## 5. Revenue Performance
Highest revenue region: West.

## 6. Profitability Analysis
Lowest-margin region: West; margin changed by -0.18 percentage points year over year.

## 7. Expense Analysis
Largest adverse budget department: Sales.

## 8. Budget Versus Actual
Budget outputs are exported in `outputs/sql_results/` and `data/powerbi_exports/budget_vs_actual.csv`.

## 9. Forecast Performance
Selected models: revenue: holt_winters, expense: holt_winters, profit: holt_winters.

## 10. Regional Performance
Highest profit region: West.

## 11. Business Unit Performance
Most profitable business unit: Enterprise.

## 12. Product Profitability
Lowest profit product: Support 1; highest profit product: Professional Services 5.

## 13. Financial Risks
Primary risk: Sales budget pressure and West margin weakness.

## 14. Growth Opportunities
Primary opportunity: Scale Enterprise while protecting high-profit products.

## 15. Prioritized Recommendations
| Priority | Supporting Evidence | Recommended Action | Expected Business Effect | Metric to Monitor |
|---|---|---|---|---|
| High | Sales has the largest adverse variance | Tighten spend approvals and review ROI | Better budget discipline | Expense budget variance % |
| High | West has the lowest margin | Review discounting, COGS, and mix | Margin stabilization | Net margin % |
| Medium | Enterprise leads profit | Protect investment in profitable channels | Sustained contribution | Business unit net profit |

## 16. Project Limitations
See `reports/project_limitations.md`.

## 17. Next Steps
Implement the Power BI report, automate refresh, and add governed source data.
