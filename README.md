# Financial Performance Analytics & Executive BI Dashboard

![Python](https://img.shields.io/badge/Python-3.10%2B-blue) ![SQLite](https://img.shields.io/badge/SQLite-analytics-green) ![Power BI](https://img.shields.io/badge/Power%20BI-ready-yellow) ![Tests](https://img.shields.io/badge/tests-pytest-brightgreen)

An end-to-end financial analytics portfolio project for a fictional multi-region company. It generates realistic financial data, validates and cleans it, builds a SQLite star-schema model, runs advanced SQL analysis, creates Python charts, forecasts revenue/expenses/profit, exports Power BI-ready datasets, and writes executive reports.

## Business Problem
Executives need to understand profitability, revenue growth, regional and product performance, budget discipline, margin pressure, expense growth, forecast accuracy, and the next six months of financial direction.

## Solution Architecture
```mermaid
flowchart LR
    A[Synthetic raw financial data] --> B[Validation and cleaning]
    B --> C[Processed analytical CSVs]
    C --> D[SQLite star schema]
    D --> E[SQL result exports]
    C --> F[Python EDA and charts]
    C --> G[Forecast models]
    C --> H[Power BI-ready exports]
    E --> I[Executive reports]
    F --> I
    G --> I
```

## Star Schema
```mermaid
erDiagram
    dim_date ||--o{ fact_financial_transactions : date_key
    dim_region ||--o{ fact_financial_transactions : region_id
    dim_department ||--o{ fact_financial_transactions : department_id
    dim_business_unit ||--o{ fact_financial_transactions : business_unit_id
    dim_product ||--o{ fact_financial_transactions : product_id
```

## Technology Stack
Python, Pandas, NumPy, Matplotlib, Scikit-learn, Statsmodels, SQLite, SQL, Jupyter, Joblib, Pytest, GitHub Actions, and Power BI-ready CSV/DAX specifications.

## Run
```bash
python -m pip install -r requirements.txt
python -m src.run_pipeline
pytest
```

## Key Deliverables
- `database/financial_analytics.db`: SQLite analytical model
- `sql/`: KPI, revenue, profitability, expense, budget, forecast, and advanced SQL
- `outputs/sql_results/`: exported SQL result CSVs
- `images/charts/`: generated high-resolution chart PNGs
- `data/powerbi_exports/`: Power BI-ready CSV model
- `reports/`: executive report, KPI dictionary, DAX, dashboard design, data dictionary, methodology, limitations
- `models/`: selected forecast model artifacts
- `tests/`: automated quality checks

## Example Charts
![Monthly Revenue Trend](images/charts/monthly_revenue_trend.png)
![Revenue by Region](images/charts/revenue_by_region.png)
![Forecast](images/charts/six_month_financial_forecast.png)

## Power BI Dashboard Pages
Executive Overview, Revenue Analysis, Profitability Analysis, Expense and Budget Analysis, Forecast and Scenario Analysis, and Executive Recommendations. The repository intentionally does not include a fake PBIX.

## Limitations
This is synthetic data intended for portfolio demonstration. Forecasts are illustrative and not production financial guidance.

## License
MIT License.
