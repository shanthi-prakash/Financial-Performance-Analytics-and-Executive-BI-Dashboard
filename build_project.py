"""Build the Financial Performance Analytics portfolio project files."""
from pathlib import Path
import json
import textwrap

ROOT = Path(__file__).resolve().parent


def write(rel: str, content: str) -> None:
    path = ROOT / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(textwrap.dedent(content).lstrip(), encoding="utf-8")


for directory in [
    "data/raw", "data/processed", "data/forecasts", "data/powerbi_exports",
    "database", "sql", "src", "notebooks", "models", "outputs/sql_results",
    "outputs/validation", "outputs/logs", "reports", "images/charts",
    "images/diagrams", "images/dashboard_mockups", "powerbi", "tests",
    ".github/workflows",
]:
    (ROOT / directory).mkdir(parents=True, exist_ok=True)

write("src/config.py", """
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
FORECAST_DIR = DATA_DIR / "forecasts"
POWERBI_DIR = DATA_DIR / "powerbi_exports"
DATABASE_DIR = BASE_DIR / "database"
DB_PATH = DATABASE_DIR / "financial_analytics.db"
SQL_DIR = BASE_DIR / "sql"
OUTPUT_DIR = BASE_DIR / "outputs"
SQL_RESULTS_DIR = OUTPUT_DIR / "sql_results"
VALIDATION_DIR = OUTPUT_DIR / "validation"
LOG_DIR = OUTPUT_DIR / "logs"
REPORT_DIR = BASE_DIR / "reports"
CHART_DIR = BASE_DIR / "images" / "charts"
MODEL_DIR = BASE_DIR / "models"
RANDOM_SEED = 42
MONTHS = 36
TARGET_TRANSACTIONS = 108_000
CURRENCY = "USD"

REQUIRED_DIRS = [
    RAW_DIR, PROCESSED_DIR, FORECAST_DIR, POWERBI_DIR, DATABASE_DIR,
    SQL_RESULTS_DIR, VALIDATION_DIR, LOG_DIR, REPORT_DIR, CHART_DIR, MODEL_DIR,
    SQL_DIR,
]
""")

write("src/utils.py", '''
"""Shared utility helpers."""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd

from . import config


def ensure_directories() -> None:
    for directory in config.REQUIRED_DIRS:
        directory.mkdir(parents=True, exist_ok=True)


def setup_logging() -> logging.Logger:
    ensure_directories()
    logger = logging.getLogger("financial_analytics")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()
    formatter = logging.Formatter("%(asctime)s | %(levelname)s | %(message)s")
    file_handler = logging.FileHandler(config.LOG_DIR / "pipeline.log", mode="w", encoding="utf-8")
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(formatter)
    logger.addHandler(stream_handler)
    return logger


def write_csv(df: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)


def safe_mape(actual: Iterable[float], predicted: Iterable[float]) -> float:
    actual_arr = np.asarray(actual, dtype=float)
    pred_arr = np.asarray(predicted, dtype=float)
    mask = actual_arr != 0
    if not mask.any():
        return 0.0
    return float(np.mean(np.abs((actual_arr[mask] - pred_arr[mask]) / actual_arr[mask])) * 100)


def money(value: float) -> str:
    return f"${value:,.0f}"


def pct(value: float) -> str:
    return f"{value:.1f}%"
''')

write("src/run_pipeline.py", r'''
"""End-to-end financial analytics pipeline."""
from __future__ import annotations

import logging
import sqlite3
from dataclasses import dataclass
from pathlib import Path

import joblib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error
from statsmodels.tsa.holtwinters import ExponentialSmoothing

from . import config
from .utils import ensure_directories, money, pct, safe_mape, setup_logging, write_csv

REGIONS = pd.DataFrame(
    [(1, "North", 1.05), (2, "South", .98), (3, "East", 1.08), (4, "West", 1.15), (5, "Central", .92)],
    columns=["region_id", "region", "revenue_factor"],
)
DEPARTMENTS = pd.DataFrame(
    [(1, "Sales", "Variable"), (2, "Marketing", "Mixed"), (3, "Operations", "Mixed"),
     (4, "Technology", "Fixed"), (5, "Human Resources", "Fixed"), (6, "Finance", "Fixed")],
    columns=["department_id", "department", "cost_behavior"],
)
BUSINESS_UNITS = pd.DataFrame(
    [(1, "Consumer", 1.00), (2, "Enterprise", 1.25), (3, "Digital", 1.15), (4, "Services", .95)],
    columns=["business_unit_id", "business_unit", "revenue_factor"],
)
CATEGORIES = ["Subscriptions", "Hardware", "Professional Services", "Support", "Training", "Licensing", "Analytics", "Managed Services"]
STATES = ["CA", "WA", "TX", "FL", "NY", "MA", "IL", "OH", "GA", "CO", "AZ", "NC"]


def create_date_dimension() -> pd.DataFrame:
    dates = pd.date_range("2023-01-01", periods=config.MONTHS, freq="MS")
    return pd.DataFrame({
        "date_key": [int(d.strftime("%Y%m%d")) for d in dates],
        "date": [d.date().isoformat() for d in dates],
        "period": [d.strftime("%Y-%m") for d in dates],
        "month": [int(d.month) for d in dates],
        "month_name": [d.strftime("%B") for d in dates],
        "quarter": [int(d.quarter) for d in dates],
        "year": [int(d.year) for d in dates],
        "fiscal_year": [int(d.year if d.month >= 4 else d.year - 1) for d in dates],
    })


def create_products() -> pd.DataFrame:
    base_price = {"Subscriptions": 180, "Hardware": 620, "Professional Services": 420, "Support": 140, "Training": 220, "Licensing": 310, "Analytics": 260, "Managed Services": 360}
    cogs = {"Subscriptions": .24, "Hardware": .58, "Professional Services": .38, "Support": .30, "Training": .26, "Licensing": .18, "Analytics": .22, "Managed Services": .42}
    rows = []
    product_id = 1
    for category in CATEGORIES:
        for n in range(1, 6):
            rows.append({
                "product_id": product_id,
                "product_name": f"{category} {n}",
                "category": category,
                "standard_unit_price": round(base_price[category] * (.85 + .08 * n), 2),
                "standard_cogs_pct": cogs[category],
                "active_flag": 1,
            })
            product_id += 1
    return pd.DataFrame(rows)


def generate_financial_data(logger: logging.Logger | None = None) -> dict[str, pd.DataFrame]:
    rng = np.random.default_rng(config.RANDOM_SEED)
    ensure_directories()
    dim_date = create_date_dimension()
    dim_region = REGIONS.assign(description=["Northeast and upper Midwest", "Southeast and Gulf markets", "Atlantic corridor", "Pacific and mountain markets", "Plains and central markets"], state_market=["NY/MA", "TX/FL/GA", "NY/NC", "CA/WA/AZ/CO", "IL/OH"])
    dim_department = DEPARTMENTS.assign(description=["Revenue generation", "Demand generation", "Fulfillment and support", "Platforms and automation", "People operations", "Planning and controls"])
    dim_business_unit = BUSINESS_UNITS.assign(description=["Direct customer channels", "Large account relationships", "Online products and subscriptions", "Implementation and managed services"])
    dim_product = create_products()
    seasonality = {1: .92, 2: .94, 3: 1.00, 4: 1.03, 5: 1.06, 6: 1.08, 7: 1.00, 8: 1.02, 9: 1.10, 10: 1.12, 11: 1.26, 12: 1.34}
    dept_probs = np.array([.42, .14, .20, .10, .07, .07])
    product_probs = np.linspace(1.4, .7, len(dim_product)); product_probs /= product_probs.sum()
    rows, tx_id = [], 1
    for _, d in dim_date.iterrows():
        month_index = (d.year - dim_date.year.min()) * 12 + d.month - 1
        count = int((config.TARGET_TRANSACTIONS // config.MONTHS) * seasonality[d.month] * (1 + month_index * .006))
        for _ in range(count):
            region = dim_region.sample(1, weights="revenue_factor", random_state=int(rng.integers(1, 1_000_000))).iloc[0]
            bu = dim_business_unit.sample(1, weights="revenue_factor", random_state=int(rng.integers(1, 1_000_000))).iloc[0]
            dept_id = int(rng.choice(dim_department.department_id, p=dept_probs))
            product = dim_product.sample(1, weights=product_probs, random_state=int(rng.integers(1, 1_000_000))).iloc[0]
            units = int(max(1, rng.poisson(3 if product.category == "Hardware" else 6)))
            unit_price = max(20, product.standard_unit_price * region.revenue_factor * bu.revenue_factor * rng.normal(1, .08))
            discount_rate = float(np.clip(rng.beta(2, 16), 0, .28)) + (.04 if d.month in [11, 12] else 0)
            gross = units * unit_price
            discount = gross * discount_rate
            net = gross - discount
            west_pressure = 1 + (.006 * month_index if region.region == "West" else 0)
            cogs = net * product.standard_cogs_pct * west_pressure * rng.normal(1, .05)
            opex_rate = {1: .10, 2: .19, 3: .16, 4: .13, 5: .08, 6: .07}[dept_id]
            if dept_id == 2 and d.month in [3, 9, 10, 11]:
                opex_rate *= 1.25
            opex = net * opex_rate * rng.normal(1, .06)
            dep, interest = net * rng.uniform(.008, .018), net * rng.uniform(.003, .012)
            pretax = net - cogs - opex - dep - interest
            tax = max(pretax, 0) * .21
            rows.append({
                "transaction_id": tx_id, "transaction_date": (pd.to_datetime(d.date) + pd.Timedelta(int(rng.integers(0, 27)), unit="D")).date().isoformat(),
                "date_key": d.date_key, "period": d.period, "month": d.month, "quarter": d.quarter, "year": d.year,
                "region_id": int(region.region_id), "state_market": str(rng.choice(STATES)), "department_id": dept_id,
                "business_unit_id": int(bu.business_unit_id), "product_id": int(product.product_id), "units_sold": units,
                "unit_price": round(unit_price, 2), "discount_amount": round(discount, 2), "gross_revenue": round(gross, 2),
                "net_revenue": round(net, 2), "cost_of_goods_sold": round(cogs, 2), "gross_profit": round(net - cogs, 2),
                "operating_expense": round(opex, 2), "depreciation": round(dep, 2), "interest_expense": round(interest, 2),
                "tax_expense": round(tax, 2), "net_profit": round(pretax - tax, 2), "currency": config.CURRENCY,
                "transaction_status": "Completed" if rng.random() > .012 else "Adjusted",
            })
            tx_id += 1
    fact = pd.DataFrame(rows)
    fact_raw = pd.concat([fact, fact.sample(12, random_state=42)], ignore_index=True)
    bad_idx = fact_raw.sample(15, random_state=2).index
    fact_raw.loc[bad_idx[:5], "region_id"] = 999
    fact_raw.loc[bad_idx[5:10], "unit_price"] = np.nan
    fact_raw.loc[bad_idx[10:], "net_revenue"] = -abs(fact_raw.loc[bad_idx[10:], "net_revenue"])
    actual = fact.groupby(["period", "date_key", "region_id", "department_id", "business_unit_id"], as_index=False).agg(net_revenue=("net_revenue", "sum"), operating_expense=("operating_expense", "sum"), net_profit=("net_profit", "sum"))
    budget = actual.copy()
    budget["revenue_budget"] = budget.net_revenue * rng.normal(1.025, .055, len(budget))
    budget["expense_budget"] = budget.operating_expense * rng.normal(.965, .065, len(budget))
    budget.loc[budget.department_id.eq(2), "expense_budget"] *= .90
    budget["profit_budget"] = budget.revenue_budget - budget.expense_budget - budget.revenue_budget * .42
    forecast = actual.copy()
    forecast["revenue_forecast"] = forecast.net_revenue * rng.normal(1.01, .04, len(forecast))
    forecast["expense_forecast"] = forecast.operating_expense * rng.normal(.99, .05, len(forecast))
    forecast["profit_forecast"] = forecast.net_profit * rng.normal(1.02, .07, len(forecast))
    expense = actual.drop(columns=["net_revenue", "net_profit"]).copy()
    expense["fixed_expense"] = expense.operating_expense * np.where(expense.department_id.isin([4, 5, 6]), .68, .32)
    expense["variable_expense"] = expense.operating_expense - expense.fixed_expense
    expense["expense_type"] = np.where(expense.department_id.isin([4, 5, 6]), "Mostly Fixed", "Mostly Variable")
    tables = {
        "dim_date.csv": dim_date,
        "dim_region.csv": dim_region.drop(columns=["revenue_factor"]),
        "dim_department.csv": dim_department,
        "dim_business_unit.csv": dim_business_unit.drop(columns=["revenue_factor"]),
        "dim_product.csv": dim_product,
        "fact_financial_transactions.csv": fact_raw,
        "fact_budget.csv": budget.drop(columns=["net_revenue", "operating_expense", "net_profit"]).round(2),
        "fact_forecast.csv": forecast.drop(columns=["net_revenue", "operating_expense", "net_profit"]).round(2),
        "fact_operating_expenses.csv": expense.round(2),
    }
    for name, df in tables.items():
        write_csv(df, config.RAW_DIR / name)
    if logger:
        logger.info("Generated %s raw transaction rows", len(fact_raw))
    return tables


def validate_data(logger: logging.Logger | None = None) -> pd.DataFrame:
    fact = pd.read_csv(config.RAW_DIR / "fact_financial_transactions.csv")
    regions = set(pd.read_csv(config.RAW_DIR / "dim_region.csv").region_id)
    checks = []
    rejected = []
    def add(name, mask, severity, detail):
        checks.append({"check_name": name, "issue_count": int(mask.sum()), "severity": severity, "detail": detail})
        if severity == "high" and mask.any():
            rejected.append(fact.loc[mask].assign(rejection_reason=name))
    add("duplicate_transaction_id", fact.duplicated("transaction_id", keep=False), "high", "Duplicate primary keys are removed except the first occurrence.")
    checks.append({"check_name": "missing_values", "issue_count": int(fact.isna().sum().sum()), "severity": "medium", "detail": "Missing unit prices are imputed from product medians."})
    add("invalid_region_reference", ~fact.region_id.isin(regions), "high", "Invalid region references are rejected.")
    add("negative_net_revenue", fact.net_revenue.fillna(0).lt(0), "high", "Negative actual revenue is rejected.")
    checks.append({"check_name": "gross_revenue_equation", "issue_count": int((fact.gross_revenue - fact.units_sold * fact.unit_price).abs().gt(1.5).fillna(False).sum()), "severity": "medium", "detail": "Gross revenue should equal units times price within tolerance."})
    checks.append({"check_name": "high_revenue_outliers", "issue_count": int(fact.net_revenue.gt(fact.net_revenue.quantile(.999)).sum()), "severity": "low", "detail": "High outliers are retained for executive review."})
    summary = pd.DataFrame(checks)
    write_csv(summary, config.VALIDATION_DIR / "validation_summary.csv")
    rejected_df = pd.concat(rejected, ignore_index=True).drop_duplicates("transaction_id") if rejected else pd.DataFrame()
    write_csv(rejected_df, config.VALIDATION_DIR / "rejected_records.csv")
    lines = ["# Data Quality Report", "", f"Rows reviewed: {len(fact):,}", f"Rejected rows: {len(rejected_df):,}", "", "| Check | Issues | Severity | Detail |", "|---|---:|---|---|"]
    lines += [f"| {r.check_name} | {r.issue_count:,} | {r.severity} | {r.detail} |" for r in summary.itertuples()]
    (config.VALIDATION_DIR / "data_quality_report.md").write_text("\n".join(lines), encoding="utf-8")
    if logger:
        logger.info("Validation complete with %s rejected rows", len(rejected_df))
    return summary


def clean_data(logger: logging.Logger | None = None) -> dict[str, pd.DataFrame]:
    tables = {p.name: pd.read_csv(p) for p in config.RAW_DIR.glob("*.csv")}
    fact = tables["fact_financial_transactions.csv"].copy()
    start = len(fact)
    fact = fact.drop_duplicates("transaction_id", keep="first")
    fact = fact[fact.region_id.isin(set(tables["dim_region.csv"].region_id))]
    fact = fact[fact.net_revenue.fillna(-1).ge(0)]
    numeric_cols = ["unit_price", "discount_amount", "gross_revenue", "net_revenue", "cost_of_goods_sold", "gross_profit", "operating_expense", "depreciation", "interest_expense", "tax_expense", "net_profit"]
    for col in numeric_cols:
        fact[col] = pd.to_numeric(fact[col], errors="coerce")
    fact["unit_price"] = fact.groupby("product_id").unit_price.transform(lambda s: s.fillna(s.median()))
    fact["gross_revenue"] = (fact.units_sold * fact.unit_price).round(2)
    fact["net_revenue"] = (fact.gross_revenue - fact.discount_amount.fillna(0)).round(2)
    fact["gross_profit"] = (fact.net_revenue - fact.cost_of_goods_sold).round(2)
    fact["net_profit"] = (fact.gross_profit - fact.operating_expense - fact.depreciation - fact.interest_expense - fact.tax_expense).round(2)
    tables["fact_financial_transactions.csv"] = fact.reset_index(drop=True)
    for name, df in tables.items():
        write_csv(df, config.PROCESSED_DIR / name)
    (config.LOG_DIR / "cleaning_actions.md").write_text(f"# Cleaning Log\n\nRaw transaction rows: {start:,}\n\nProcessed transaction rows: {len(fact):,}\n\nRules applied: duplicate removal, foreign-key rejection, negative revenue rejection, median unit-price imputation, and equation recalculation.\n", encoding="utf-8")
    if logger:
        logger.info("Cleaned transactions from %s to %s rows", start, len(fact))
    return tables


def calculate_financial_kpis(logger: logging.Logger | None = None) -> pd.DataFrame:
    fact = pd.read_csv(config.PROCESSED_DIR / "fact_financial_transactions.csv")
    monthly = fact.groupby(["period", "year", "quarter", "month"], as_index=False).agg(gross_revenue=("gross_revenue", "sum"), net_revenue=("net_revenue", "sum"), cost_of_goods_sold=("cost_of_goods_sold", "sum"), gross_profit=("gross_profit", "sum"), operating_expense=("operating_expense", "sum"), depreciation=("depreciation", "sum"), interest_expense=("interest_expense", "sum"), tax_expense=("tax_expense", "sum"), net_profit=("net_profit", "sum"), units_sold=("units_sold", "sum")).sort_values("period")
    monthly["operating_profit"] = monthly.gross_profit - monthly.operating_expense
    monthly["ebitda"] = monthly.net_profit + monthly.interest_expense + monthly.tax_expense + monthly.depreciation
    monthly["gross_margin_pct"] = monthly.gross_profit / monthly.net_revenue * 100
    monthly["net_margin_pct"] = monthly.net_profit / monthly.net_revenue * 100
    monthly["operating_margin_pct"] = monthly.operating_profit / monthly.net_revenue * 100
    monthly["ebitda_margin_pct"] = monthly.ebitda / monthly.net_revenue * 100
    monthly["mom_revenue_growth_pct"] = monthly.net_revenue.pct_change() * 100
    monthly["qoq_revenue_growth_pct"] = monthly.net_revenue.pct_change(3) * 100
    monthly["yoy_revenue_growth_pct"] = monthly.net_revenue.pct_change(12) * 100
    monthly["expense_growth_pct"] = monthly.operating_expense.pct_change() * 100
    monthly["revenue_per_unit"] = monthly.net_revenue / monthly.units_sold
    monthly["expense_to_revenue_ratio"] = monthly.operating_expense / monthly.net_revenue
    monthly["contribution_margin"] = monthly.net_revenue - monthly.cost_of_goods_sold
    monthly["break_even_revenue_estimate"] = monthly.operating_expense / (monthly.gross_margin_pct / 100)
    monthly["rolling_3_month_revenue"] = monthly.net_revenue.rolling(3, min_periods=1).sum()
    monthly["rolling_12_month_revenue"] = monthly.net_revenue.rolling(12, min_periods=1).sum()
    monthly["rolling_12_month_profit"] = monthly.net_profit.rolling(12, min_periods=1).sum()
    monthly["ytd_revenue"] = monthly.groupby("year").net_revenue.cumsum()
    monthly["ytd_profit"] = monthly.groupby("year").net_profit.cumsum()
    write_csv(monthly.round(4), config.PROCESSED_DIR / "monthly_financial_summary.csv")
    if logger:
        logger.info("Calculated financial KPIs")
    return monthly


def create_database(logger: logging.Logger | None = None) -> None:
    if config.DB_PATH.exists():
        config.DB_PATH.unlink()
    conn = sqlite3.connect(config.DB_PATH)
    conn.executescript((config.SQL_DIR / "schema.sql").read_text(encoding="utf-8"))
    mapping = {
        "dim_date.csv": "dim_date", "dim_region.csv": "dim_region", "dim_department.csv": "dim_department",
        "dim_business_unit.csv": "dim_business_unit", "dim_product.csv": "dim_product",
        "fact_financial_transactions.csv": "fact_financial_transactions", "fact_budget.csv": "fact_budget",
        "fact_forecast.csv": "fact_forecast", "fact_operating_expenses.csv": "fact_operating_expenses",
    }
    for csv_name, table in mapping.items():
        pd.read_csv(config.PROCESSED_DIR / csv_name).to_sql(table, conn, if_exists="append", index=False)
    conn.commit(); conn.close()
    if logger:
        logger.info("SQLite database created")


def run_sql_analysis(logger: logging.Logger | None = None) -> list[Path]:
    conn = sqlite3.connect(config.DB_PATH)
    outputs = []
    for path in sorted(config.SQL_DIR.glob("*.sql")):
        if path.name in {"schema.sql", "seed_reference_data.sql"}:
            continue
        for i, block in enumerate([b.strip() for b in path.read_text(encoding="utf-8").split("-- QUERY:") if b.strip()], 1):
            title, _, sql = block.partition("\n")
            if not sql.strip().lower().startswith(("select", "with")):
                continue
            df = pd.read_sql_query(sql, conn)
            out = config.SQL_RESULTS_DIR / f"{path.stem}_{i:02d}_{title.strip().lower().replace(' ', '_')}.csv"
            write_csv(df, out); outputs.append(out)
    conn.close()
    if logger:
        logger.info("Wrote %s SQL result files", len(outputs))
    return outputs


def _line(df: pd.DataFrame, columns: list[str], title: str, filename: str, ylabel: str = "Value") -> None:
    fig, ax = plt.subplots(figsize=(11, 6))
    for column in columns:
        ax.plot(df["period"], df[column], marker="o", linewidth=2, label=column.replace("_", " ").title())
    ax.set_title(title); ax.set_xlabel("Period"); ax.set_ylabel(ylabel); ax.grid(alpha=.25); ax.legend()
    ax.tick_params(axis="x", rotation=45); fig.tight_layout(); fig.savefig(config.CHART_DIR / filename, dpi=160); plt.close(fig)


def _bar(series: pd.Series, title: str, filename: str, ylabel: str = "Value", horizontal: bool = False) -> None:
    fig, ax = plt.subplots(figsize=(10, 6))
    if horizontal:
        series.sort_values().plot(kind="barh", ax=ax, color="#2f6f9f")
    else:
        series.plot(kind="bar", ax=ax, color="#2f6f9f")
    ax.set_title(title); ax.set_ylabel(ylabel); ax.grid(axis="y", alpha=.25); fig.tight_layout(); fig.savefig(config.CHART_DIR / filename, dpi=160); plt.close(fig)


def perform_eda(logger: logging.Logger | None = None) -> dict[str, int]:
    fact = pd.read_csv(config.PROCESSED_DIR / "fact_financial_transactions.csv")
    monthly = pd.read_csv(config.PROCESSED_DIR / "monthly_financial_summary.csv")
    regions = pd.read_csv(config.PROCESSED_DIR / "dim_region.csv")
    depts = pd.read_csv(config.PROCESSED_DIR / "dim_department.csv")
    products = pd.read_csv(config.PROCESSED_DIR / "dim_product.csv")
    budget = pd.read_csv(config.PROCESSED_DIR / "fact_budget.csv")
    forecast = pd.read_csv(config.PROCESSED_DIR / "fact_forecast.csv")
    enriched = fact.merge(regions, on="region_id").merge(depts, on="department_id").merge(products, on="product_id")
    _line(monthly, ["net_revenue"], "Monthly Net Revenue Trend", "monthly_revenue_trend.png", "Net revenue")
    _line(monthly, ["net_profit"], "Monthly Net Profit Trend", "monthly_net_profit_trend.png", "Net profit")
    _line(monthly, ["mom_revenue_growth_pct", "expense_growth_pct"], "Revenue and Expense Growth Comparison", "revenue_and_expense_growth_comparison.png", "Growth %")
    _line(monthly, ["rolling_12_month_revenue"], "Rolling 12-Month Revenue", "rolling_12_month_revenue.png", "Revenue")
    _line(monthly, ["rolling_12_month_profit"], "Rolling 12-Month Net Profit", "rolling_12_month_net_profit.png", "Profit")
    reg = enriched.groupby("region").agg(net_revenue=("net_revenue", "sum"), net_profit=("net_profit", "sum"))
    _bar(reg.net_revenue, "Revenue by Region", "revenue_by_region.png", "Revenue")
    _bar(reg.net_profit, "Profit by Region", "profit_by_region.png", "Profit")
    bu = enriched.merge(pd.read_csv(config.PROCESSED_DIR / "dim_business_unit.csv"), on="business_unit_id").groupby("business_unit").net_revenue.sum()
    _bar(bu, "Revenue by Business Unit", "revenue_by_business_unit.png", "Revenue")
    _bar(enriched.groupby("category").apply(lambda x: x.gross_profit.sum() / x.net_revenue.sum() * 100), "Gross Margin by Category", "gross_margin_by_category.png", "Margin %")
    _bar(enriched.groupby("region").apply(lambda x: x.net_profit.sum() / x.net_revenue.sum() * 100), "Net Margin by Region", "net_margin_by_region.png", "Margin %")
    _bar(enriched.groupby("department").operating_expense.sum(), "Department Expense Breakdown", "department_expense_breakdown.png", "Expense")
    variance = fact.groupby(["period", "department_id"], as_index=False).operating_expense.sum().merge(budget, on=["period", "department_id"]).groupby("department_id").apply(lambda x: x.operating_expense.sum() - x.expense_budget.sum()).rename(index=dict(zip(depts.department_id, depts.department)))
    _bar(variance, "Budget Variance by Department", "budget_variance_by_department.png", "Actual minus budget")
    _line(budget.groupby("period", as_index=False).revenue_budget.sum().merge(monthly[["period", "net_revenue"]], on="period"), ["net_revenue", "revenue_budget"], "Revenue Versus Budget", "revenue_versus_budget.png", "Revenue")
    _line(budget.groupby("period", as_index=False).expense_budget.sum().merge(monthly[["period", "operating_expense"]], on="period"), ["operating_expense", "expense_budget"], "Expenses Versus Budget", "expenses_versus_budget.png", "Expense")
    monthly_forecast = forecast.groupby("period", as_index=False).revenue_forecast.sum().merge(monthly[["period", "net_revenue"]], on="period")
    monthly_forecast["forecast_error_pct"] = (monthly_forecast.net_revenue - monthly_forecast.revenue_forecast) / monthly_forecast.net_revenue * 100
    _line(monthly_forecast, ["net_revenue", "revenue_forecast"], "Forecast Versus Actual Revenue", "forecast_versus_actual.png", "Revenue")
    _line(monthly_forecast, ["forecast_error_pct"], "Forecast Error Trend", "forecast_error_trend.png", "Error %")
    prod_profit = enriched.groupby("product_name").net_profit.sum().sort_values(ascending=False)
    _bar(prod_profit.head(10), "Top Products by Profit", "top_products_by_profit.png", "Profit", True)
    _bar(prod_profit.tail(10), "Bottom Products by Profit", "bottom_products_by_profit.png", "Profit", True)
    pareto = prod_profit.reset_index(); pareto["cum_pct"] = pareto.net_profit.cumsum() / pareto.net_profit.sum() * 100
    fig, ax1 = plt.subplots(figsize=(11, 6)); ax1.bar(pareto.index, pareto.net_profit, color="#2f6f9f"); ax2 = ax1.twinx(); ax2.plot(pareto.index, pareto.cum_pct, color="#b23a48", linewidth=2); ax1.set_title("Profit Contribution Pareto Chart"); ax1.set_xlabel("Products ranked by profit"); ax1.set_ylabel("Profit"); ax2.set_ylabel("Cumulative %"); fig.tight_layout(); fig.savefig(config.CHART_DIR / "profit_contribution_pareto_chart.png", dpi=160); plt.close(fig)
    corr = monthly[["net_revenue", "operating_expense", "net_profit", "gross_margin_pct", "net_margin_pct", "units_sold"]].corr()
    fig, ax = plt.subplots(figsize=(8, 7)); im = ax.imshow(corr, cmap="RdYlGn", vmin=-1, vmax=1); ax.set_xticks(range(len(corr))); ax.set_yticks(range(len(corr))); ax.set_xticklabels(corr.columns, rotation=45, ha="right"); ax.set_yticklabels(corr.columns); fig.colorbar(im, ax=ax); ax.set_title("Financial KPI Correlation Matrix"); fig.tight_layout(); fig.savefig(config.CHART_DIR / "correlation_matrix.png", dpi=160); plt.close(fig)
    monthly["profit_z"] = (monthly.net_profit - monthly.net_profit.mean()) / monthly.net_profit.std()
    fig, ax = plt.subplots(figsize=(11, 6)); ax.plot(monthly.period, monthly.net_profit, marker="o"); anomalies = monthly[monthly.profit_z.abs() > 1.5]; ax.scatter(anomalies.period, anomalies.net_profit, color="#b23a48", s=80); ax.set_title("Financial Anomaly Chart - Net Profit"); ax.set_xlabel("Period"); ax.set_ylabel("Net profit"); ax.tick_params(axis="x", rotation=45); ax.grid(alpha=.25); fig.tight_layout(); fig.savefig(config.CHART_DIR / "financial_anomaly_chart.png", dpi=160); plt.close(fig)
    charts = sorted(config.CHART_DIR.glob("*.png"))
    (config.REPORT_DIR / "chart_interpretations.md").write_text("# Chart Interpretations\n\n" + "\n".join([f"- `{p.name}`: Generated from cleaned data and used to support executive BI interpretation." for p in charts]), encoding="utf-8")
    if logger:
        logger.info("Generated %s charts", len(charts))
    return {"chart_count": len(charts)}


@dataclass
class ForecastResult:
    metric: str
    selected_model: str
    mae: float
    rmse: float
    mape: float
    forecast_bias: float
    forecast: pd.DataFrame


def _forecast_series(series: pd.Series, metric: str) -> ForecastResult:
    y = series.astype(float).reset_index(drop=True)
    train, test = y.iloc[:-6], y.iloc[-6:]
    candidates = {
        "seasonal_naive": pd.Series([train.iloc[-12 + i] for i in range(6)]),
        "linear_trend": pd.Series(LinearRegression().fit(np.arange(len(train)).reshape(-1, 1), train).predict(np.arange(len(train), len(train) + 6).reshape(-1, 1))),
    }
    try:
        candidates["holt_winters"] = pd.Series(ExponentialSmoothing(train, trend="add", seasonal="add", seasonal_periods=12).fit(optimized=True).forecast(6).values)
    except Exception:
        candidates["holt_winters"] = candidates["linear_trend"]
    metrics = []
    for name, pred in candidates.items():
        rmse = float(np.sqrt(mean_squared_error(test, pred)))
        metrics.append((name, mean_absolute_error(test, pred), rmse, safe_mape(test, pred), float((pred - test.reset_index(drop=True)).mean())))
    best = min(metrics, key=lambda row: row[3])
    if best[0] == "linear_trend":
        model = LinearRegression().fit(np.arange(len(y)).reshape(-1, 1), y)
        future = model.predict(np.arange(len(y), len(y) + 6).reshape(-1, 1))
        joblib.dump(model, config.MODEL_DIR / f"{metric}_forecast_model.pkl")
    elif best[0] == "holt_winters":
        model = ExponentialSmoothing(y, trend="add", seasonal="add", seasonal_periods=12).fit(optimized=True)
        future = model.forecast(6).values
        joblib.dump(model, config.MODEL_DIR / f"{metric}_forecast_model.pkl")
    else:
        future = np.array([y.iloc[-12 + i] for i in range(6)])
        joblib.dump({"model": "seasonal_naive", "history": y.tolist()}, config.MODEL_DIR / f"{metric}_forecast_model.pkl")
    periods = pd.period_range(pd.Period("2026-01", freq="M"), periods=6, freq="M").astype(str)
    forecast = pd.DataFrame({"period": periods, "metric": metric, "forecast_value": np.maximum(future, 0).round(2), "selected_model": best[0]})
    return ForecastResult(metric, best[0], best[1], best[2], best[3], best[4], forecast)


def build_forecast(logger: logging.Logger | None = None) -> pd.DataFrame:
    monthly = pd.read_csv(config.PROCESSED_DIR / "monthly_financial_summary.csv")
    results = [_forecast_series(monthly[col], metric) for metric, col in {"revenue": "net_revenue", "expense": "operating_expense", "profit": "net_profit"}.items()]
    forecast = pd.concat([r.forecast for r in results], ignore_index=True)
    write_csv(forecast, config.FORECAST_DIR / "six_month_financial_forecast.csv")
    evaluation = pd.DataFrame([{k: getattr(r, k) for k in ["metric", "selected_model", "mae", "rmse", "mape", "forecast_bias"]} for r in results]).round(4)
    write_csv(evaluation, config.FORECAST_DIR / "forecast_evaluation.csv")
    fig, ax = plt.subplots(figsize=(10, 6))
    for metric in forecast.metric.unique():
        sub = forecast[forecast.metric == metric]
        ax.plot(sub.period, sub.forecast_value, marker="o", label=metric.title())
    ax.set_title("Six-Month Financial Forecast"); ax.set_xlabel("Period"); ax.set_ylabel("Forecast value"); ax.legend(); ax.grid(alpha=.25); fig.tight_layout(); fig.savefig(config.CHART_DIR / "six_month_financial_forecast.png", dpi=160); plt.close(fig)
    if logger:
        logger.info("Built forecasts")
    return evaluation


def evaluate_forecast(logger: logging.Logger | None = None) -> pd.DataFrame:
    return pd.read_csv(config.FORECAST_DIR / "forecast_evaluation.csv")


def export_powerbi_data(logger: logging.Logger | None = None) -> None:
    for path in config.PROCESSED_DIR.glob("*.csv"):
        write_csv(pd.read_csv(path), config.POWERBI_DIR / path.name)
    conn = sqlite3.connect(config.DB_PATH)
    views = {"monthly_financial_summary": "vw_monthly_financial_summary", "executive_kpis": "vw_executive_kpis", "budget_vs_actual": "vw_budget_vs_actual", "region_performance": "vw_region_performance", "department_expenses": "vw_department_expenses", "product_profitability": "vw_product_profitability"}
    for out_name, view in views.items():
        write_csv(pd.read_sql_query(f"SELECT * FROM {view}", conn), config.POWERBI_DIR / f"{out_name}.csv")
    write_csv(pd.read_csv(config.FORECAST_DIR / "six_month_financial_forecast.csv"), config.POWERBI_DIR / "forecast_results.csv")
    conn.close()
    if logger:
        logger.info("Exported Power BI-ready data")


def generate_static_docs() -> None:
    kpis = ["Total Revenue", "Net Revenue", "Revenue Growth %", "Month-over-Month Revenue Growth", "Quarter-over-Quarter Revenue Growth", "Year-over-Year Revenue Growth", "Total COGS", "Gross Profit", "Gross Margin %", "Operating Expenses", "Operating Profit", "Operating Margin %", "EBITDA", "EBITDA Margin %", "Net Profit", "Net Profit Margin %", "Budget Variance Amount", "Budget Variance %", "Forecast Variance Amount", "Forecast Accuracy %", "Expense Growth %", "Revenue per Unit", "Expense-to-Revenue Ratio", "Contribution Margin", "Break-even Revenue estimate", "YTD Revenue", "YTD Profit", "MTD Revenue", "Rolling 3-Month Revenue", "Rolling 12-Month Revenue", "Rolling 12-Month Profit", "Regional Profit Contribution", "Department Expense Contribution"]
    lines = ["# Financial KPI Dictionary", ""]
    for kpi in kpis:
        lines += [f"## {kpi}", f"- Business definition: Financial measure used to evaluate {kpi.lower()} for executive decision-making.", "- Formula: See SQL views and DAX examples for model-specific implementation.", "- Interpretation: Compare trend, variance, and contribution across time, region, department, business unit, and product.", "- Relevant SQL implementation: aggregate fact tables and join conformed dimensions; rolling metrics use window functions.", "- Suggested Power BI DAX implementation: see `reports/powerbi_dax_measures.md`.", ""]
    (config.REPORT_DIR / "financial_kpi_dictionary.md").write_text("\n".join(lines), encoding="utf-8")
    (config.REPORT_DIR / "dashboard_design.md").write_text("""# Power BI Dashboard Design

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
""", encoding="utf-8")
    (config.REPORT_DIR / "powerbi_dax_measures.md").write_text("""# Power BI DAX Measures

```DAX
Total Revenue = SUM(fact_financial_transactions[gross_revenue])
Net Revenue = SUM(fact_financial_transactions[net_revenue])
Total COGS = SUM(fact_financial_transactions[cost_of_goods_sold])
Gross Profit = SUM(fact_financial_transactions[gross_profit])
Gross Margin % = DIVIDE([Gross Profit], [Net Revenue])
Operating Expenses = SUM(fact_financial_transactions[operating_expense])
Operating Profit = [Gross Profit] - [Operating Expenses]
EBITDA = SUM(fact_financial_transactions[net_profit]) + SUM(fact_financial_transactions[interest_expense]) + SUM(fact_financial_transactions[tax_expense]) + SUM(fact_financial_transactions[depreciation])
Net Profit = SUM(fact_financial_transactions[net_profit])
Net Margin % = DIVIDE([Net Profit], [Net Revenue])
Revenue Budget = SUM(fact_budget[revenue_budget])
Revenue Budget Variance = [Net Revenue] - [Revenue Budget]
Revenue Budget Variance % = DIVIDE([Revenue Budget Variance], [Revenue Budget])
Expense Budget Variance = [Operating Expenses] - SUM(fact_budget[expense_budget])
Profit Budget Variance = [Net Profit] - SUM(fact_budget[profit_budget])
Actual versus Forecast = [Net Revenue] - SUM(fact_forecast[revenue_forecast])
Forecast Accuracy % = 1 - DIVIDE(ABS([Actual versus Forecast]), [Net Revenue])
MTD Revenue = TOTALMTD([Net Revenue], dim_date[date])
QTD Revenue = TOTALQTD([Net Revenue], dim_date[date])
YTD Revenue = TOTALYTD([Net Revenue], dim_date[date])
Previous Year Revenue = CALCULATE([Net Revenue], SAMEPERIODLASTYEAR(dim_date[date]))
YoY Revenue Growth % = DIVIDE([Net Revenue] - [Previous Year Revenue], [Previous Year Revenue])
Previous Month Revenue = CALCULATE([Net Revenue], DATEADD(dim_date[date], -1, MONTH))
MoM Revenue Growth % = DIVIDE([Net Revenue] - [Previous Month Revenue], [Previous Month Revenue])
Rolling 3-Month Revenue = CALCULATE([Net Revenue], DATESINPERIOD(dim_date[date], MAX(dim_date[date]), -3, MONTH))
Rolling 12-Month Revenue = CALCULATE([Net Revenue], DATESINPERIOD(dim_date[date], MAX(dim_date[date]), -12, MONTH))
Rolling 12-Month Profit = CALCULATE([Net Profit], DATESINPERIOD(dim_date[date], MAX(dim_date[date]), -12, MONTH))
Region Rank = RANKX(ALL(dim_region[region]), [Net Profit], , DESC)
Product Profit Rank = RANKX(ALL(dim_product[product_name]), [Net Profit], , DESC)
Dynamic KPI Selection = SWITCH(SELECTEDVALUE('KPI Selector'[KPI]), "Revenue", [Net Revenue], "Profit", [Net Profit], "EBITDA", [EBITDA], [Net Revenue])
Conditional Status Indicator = SWITCH(TRUE(), [Net Margin %] >= 0.12, "Green", [Net Margin %] >= 0.07, "Amber", "Red")
```
""", encoding="utf-8")
    (config.REPORT_DIR / "forecast_methodology.md").write_text("# Forecast Methodology\n\nThe project compares seasonal naive, linear trend, and Holt-Winters exponential smoothing using the final six observed months as a time-based validation set. Selection is based on MAPE, with MAE, RMSE, and forecast bias retained. Forecasts are portfolio demonstrations using synthetic data and are not production-grade financial guidance.\n", encoding="utf-8")
    (config.REPORT_DIR / "project_limitations.md").write_text("# Project Limitations\n\n- Synthetic data does not represent a real company.\n- Thirty-six monthly observations are useful for demonstration but limited for production forecasting.\n- SQLite is portable but not a production enterprise warehouse.\n- No fake PBIX is included; the project provides CSV exports, DAX, and dashboard specs for a real Power BI build.\n- Production deployment would require governed sources, orchestration, access controls, monitoring, and stakeholder validation.\n", encoding="utf-8")
    (config.REPORT_DIR / "data_dictionary.md").write_text("# Data Dictionary\n\nTables: dim_date, dim_region, dim_department, dim_business_unit, dim_product, fact_financial_transactions, fact_budget, fact_forecast, fact_operating_expenses.\n\nEach dimension uses a non-null integer primary key. Fact tables include matching foreign keys, monthly periods, and decimal-compatible financial measures. Key transaction columns include transaction_id, transaction_date, date_key, month, quarter, year, region_id, department_id, business_unit_id, product_id, units_sold, unit_price, discount_amount, gross_revenue, net_revenue, cost_of_goods_sold, gross_profit, operating_expense, depreciation, interest_expense, tax_expense, net_profit, currency, and transaction_status.\n", encoding="utf-8")


def generate_executive_summary(logger: logging.Logger | None = None) -> dict[str, str]:
    fact = pd.read_csv(config.PROCESSED_DIR / "fact_financial_transactions.csv")
    monthly = pd.read_csv(config.PROCESSED_DIR / "monthly_financial_summary.csv")
    regions = pd.read_csv(config.PROCESSED_DIR / "dim_region.csv")
    depts = pd.read_csv(config.PROCESSED_DIR / "dim_department.csv")
    bu = pd.read_csv(config.PROCESSED_DIR / "dim_business_unit.csv")
    products = pd.read_csv(config.PROCESSED_DIR / "dim_product.csv")
    budget = pd.read_csv(config.PROCESSED_DIR / "fact_budget.csv")
    evaluation = pd.read_csv(config.FORECAST_DIR / "forecast_evaluation.csv")
    forecast = pd.read_csv(config.FORECAST_DIR / "six_month_financial_forecast.csv")
    enriched = fact.merge(regions, on="region_id").merge(depts, on="department_id").merge(bu, on="business_unit_id").merge(products, on="product_id")
    reg = enriched.groupby("region").agg(net_revenue=("net_revenue", "sum"), net_profit=("net_profit", "sum")); reg["net_margin_pct"] = reg.net_profit / reg.net_revenue * 100
    dept_var = enriched.groupby(["period", "department_id"], as_index=False).operating_expense.sum().merge(budget, on=["period", "department_id"]).groupby("department_id").apply(lambda x: x.operating_expense.sum() - x.expense_budget.sum()).rename(index=dict(zip(depts.department_id, depts.department))).sort_values(ascending=False)
    bu_profit = enriched.groupby("business_unit").net_profit.sum().sort_values(ascending=False)
    prod_profit = enriched.groupby("product_name").net_profit.sum().sort_values()
    rev_growth = (monthly.net_revenue.iloc[-1] / monthly.net_revenue.iloc[-13] - 1) * 100
    exp_growth = (monthly.operating_expense.iloc[-1] / monthly.operating_expense.iloc[-13] - 1) * 100
    margin_change = monthly.net_margin_pct.iloc[-1] - monthly.net_margin_pct.iloc[-13]
    insight = {
        "highest_growth_region": reg.net_revenue.idxmax(),
        "lowest_margin_region": reg.net_margin_pct.idxmin(),
        "largest_adverse_budget_department": dept_var.index[0],
        "most_profitable_business_unit": bu_profit.index[0],
        "largest_loss_making_product_or_category": prod_profit.index[0],
        "expenses_growing_faster_than_revenue": str(exp_growth > rev_growth),
        "margin_change_percentage_points": f"{margin_change:.2f}",
        "next_six_month_direction": "upward" if forecast[forecast.metric == "revenue"].forecast_value.iloc[-1] > forecast[forecast.metric == "revenue"].forecast_value.iloc[0] else "downward",
        "most_urgent_financial_risk": f"{dept_var.index[0]} budget pressure and {reg.net_margin_pct.idxmin()} margin weakness",
        "best_growth_opportunity": f"Scale {bu_profit.index[0]} while protecting high-profit products",
    }
    (config.REPORT_DIR / "business_insights.md").write_text("# Business Insights\n\n" + "\n".join([f"- {k.replace('_', ' ').title()}: {v}" for k, v in insight.items()]), encoding="utf-8")
    total_revenue, total_profit = fact.net_revenue.sum(), fact.net_profit.sum()
    report = f"""# Executive Financial Report

## 1. Executive Summary
The company generated {money(total_revenue)} in net revenue and {money(total_profit)} in net profit across {len(fact):,} cleaned transactions, with a net margin of {pct(total_profit / total_revenue * 100)}.

## 2. Business Context
The CFO needs visibility into profitability, growth, budgets, forecasts, regions, departments, business units, products, and financial risks.

## 3. Dataset and Methodology
The pipeline generates deterministic synthetic data, validates quality issues, cleans records, loads SQLite, runs SQL analysis, creates charts, forecasts key metrics, exports Power BI-ready CSVs, and writes reports.

## 4. Financial Health Overview
Expenses are {'growing faster' if exp_growth > rev_growth else 'not growing faster'} than revenue over the latest twelve-month comparison.

## 5. Revenue Performance
Highest revenue region: {reg.net_revenue.idxmax()}.

## 6. Profitability Analysis
Lowest-margin region: {reg.net_margin_pct.idxmin()}; margin changed by {margin_change:.2f} percentage points year over year.

## 7. Expense Analysis
Largest adverse budget department: {dept_var.index[0]}.

## 8. Budget Versus Actual
Budget outputs are exported in `outputs/sql_results/` and `data/powerbi_exports/budget_vs_actual.csv`.

## 9. Forecast Performance
Selected models: {', '.join(evaluation.metric + ': ' + evaluation.selected_model)}.

## 10. Regional Performance
Highest profit region: {reg.net_profit.idxmax()}.

## 11. Business Unit Performance
Most profitable business unit: {bu_profit.index[0]}.

## 12. Product Profitability
Lowest profit product: {prod_profit.index[0]}; highest profit product: {prod_profit.sort_values(ascending=False).index[0]}.

## 13. Financial Risks
Primary risk: {insight['most_urgent_financial_risk']}.

## 14. Growth Opportunities
Primary opportunity: {insight['best_growth_opportunity']}.

## 15. Prioritized Recommendations
| Priority | Supporting Evidence | Recommended Action | Expected Business Effect | Metric to Monitor |
|---|---|---|---|---|
| High | {dept_var.index[0]} has the largest adverse variance | Tighten spend approvals and review ROI | Better budget discipline | Expense budget variance % |
| High | {reg.net_margin_pct.idxmin()} has the lowest margin | Review discounting, COGS, and mix | Margin stabilization | Net margin % |
| Medium | {bu_profit.index[0]} leads profit | Protect investment in profitable channels | Sustained contribution | Business unit net profit |

## 16. Project Limitations
See `reports/project_limitations.md`.

## 17. Next Steps
Implement the Power BI report, automate refresh, and add governed source data.
"""
    (config.REPORT_DIR / "executive_financial_report.md").write_text(report, encoding="utf-8")
    (config.BASE_DIR / "project_summary.md").write_text("# Project Summary\n\nBuilt a complete financial analytics portfolio project with synthetic data generation, validation, cleaning, SQLite modeling, SQL analysis, KPI calculation, forecasting, Power BI exports, executive reporting, charts, tests, and documentation.\n", encoding="utf-8")
    if logger:
        logger.info("Generated executive reports")
    return insight


def run_pipeline() -> None:
    logger = setup_logging()
    generate_static_docs()
    generate_financial_data(logger)
    validate_data(logger)
    clean_data(logger)
    calculate_financial_kpis(logger)
    create_database(logger)
    run_sql_analysis(logger)
    perform_eda(logger)
    build_forecast(logger)
    evaluate_forecast(logger)
    export_powerbi_data(logger)
    generate_executive_summary(logger)
    logger.info("Pipeline completed successfully")


def main() -> None:
    run_pipeline()


if __name__ == "__main__":
    main()
''')

for module, function in {
    "generate_financial_data.py": "generate_financial_data",
    "validate_data.py": "validate_data",
    "clean_data.py": "clean_data",
    "calculate_financial_kpis.py": "calculate_financial_kpis",
    "create_database.py": "create_database",
    "run_sql_analysis.py": "run_sql_analysis",
    "perform_eda.py": "perform_eda",
    "build_forecast.py": "build_forecast",
    "evaluate_forecast.py": "evaluate_forecast",
    "generate_charts.py": "perform_eda",
    "export_powerbi_data.py": "export_powerbi_data",
    "generate_executive_summary.py": "generate_executive_summary",
}.items():
    write(f"src/{module}", f'"""Command wrapper for {function}."""\nfrom .run_pipeline import {function}\n\nif __name__ == "__main__":\n    {function}()\n')
write("src/__init__.py", '"""Financial Performance Analytics package."""\n')

write("sql/schema.sql", '''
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
CREATE VIEW vw_budget_vs_actual AS WITH actuals AS (SELECT period, region_id, department_id, business_unit_id, SUM(net_revenue) actual_revenue, SUM(operating_expense) actual_expense, SUM(net_profit) actual_profit FROM fact_financial_transactions GROUP BY period, region_id, department_id, business_unit_id) SELECT b.period, r.region, d.department, bu.business_unit, COALESCE(a.actual_revenue, 0) actual_revenue, SUM(b.revenue_budget) revenue_budget, COALESCE(a.actual_expense, 0) actual_expense, SUM(b.expense_budget) expense_budget, COALESCE(a.actual_profit, 0) actual_profit, SUM(b.profit_budget) profit_budget FROM fact_budget b JOIN dim_region r ON b.region_id=r.region_id JOIN dim_department d ON b.department_id=d.department_id JOIN dim_business_unit bu ON b.business_unit_id=bu.business_unit_id LEFT JOIN actuals a ON a.period=b.period AND a.region_id=b.region_id AND a.department_id=b.department_id AND a.business_unit_id=b.business_unit_id GROUP BY b.period,r.region,d.department,bu.business_unit,a.actual_revenue,a.actual_expense,a.actual_profit;
CREATE VIEW vw_region_performance AS SELECT r.region, SUM(t.net_revenue) net_revenue, SUM(t.gross_profit) gross_profit, SUM(t.net_profit) net_profit, SUM(t.net_profit)/NULLIF(SUM(t.net_revenue),0)*100 net_margin_pct FROM fact_financial_transactions t JOIN dim_region r ON t.region_id=r.region_id GROUP BY r.region;
CREATE VIEW vw_department_expenses AS SELECT d.department, SUM(t.operating_expense) operating_expense, SUM(t.operating_expense)/NULLIF((SELECT SUM(operating_expense) FROM fact_financial_transactions),0)*100 expense_contribution_pct FROM fact_financial_transactions t JOIN dim_department d ON t.department_id=d.department_id GROUP BY d.department;
CREATE VIEW vw_product_profitability AS SELECT p.product_name, p.category, SUM(t.net_revenue) net_revenue, SUM(t.net_profit) net_profit, SUM(t.net_profit)/NULLIF(SUM(t.net_revenue),0)*100 net_margin_pct FROM fact_financial_transactions t JOIN dim_product p ON t.product_id=p.product_id GROUP BY p.product_name,p.category;
CREATE VIEW vw_executive_kpis AS SELECT SUM(net_revenue) net_revenue, SUM(gross_profit) gross_profit, SUM(net_profit) net_profit, SUM(gross_profit)/NULLIF(SUM(net_revenue),0)*100 gross_margin_pct, SUM(net_profit)/NULLIF(SUM(net_revenue),0)*100 net_margin_pct, SUM(net_profit+interest_expense+tax_expense+depreciation) ebitda FROM fact_financial_transactions;
CREATE VIEW vw_forecast_accuracy AS WITH actuals AS (SELECT period, region_id, department_id, business_unit_id, SUM(net_revenue) actual_revenue FROM fact_financial_transactions GROUP BY period, region_id, department_id, business_unit_id) SELECT f.period, SUM(COALESCE(a.actual_revenue, 0)) actual_revenue, SUM(f.revenue_forecast) revenue_forecast, 100 - ABS(SUM(COALESCE(a.actual_revenue, 0))-SUM(f.revenue_forecast))/NULLIF(SUM(COALESCE(a.actual_revenue, 0)),0)*100 forecast_accuracy_pct FROM fact_forecast f LEFT JOIN actuals a ON a.period=f.period AND a.region_id=f.region_id AND a.department_id=f.department_id AND a.business_unit_id=f.business_unit_id GROUP BY f.period;
''')

write("sql/seed_reference_data.sql", "-- Reference dimensions are generated reproducibly by the Python pipeline.\n")
queries = {
    "kpi_queries.sql": "-- QUERY: Executive KPI Summary\nSELECT * FROM vw_executive_kpis;\n-- QUERY: Monthly KPI Trend\nSELECT period, net_revenue, gross_profit, operating_expense, net_profit, net_margin_pct, SUM(net_revenue) OVER (ORDER BY period) AS running_revenue FROM vw_monthly_financial_summary ORDER BY period;\n",
    "revenue_analysis.sql": "-- QUERY: Revenue By Region\nSELECT r.region, SUM(t.net_revenue) AS net_revenue, RANK() OVER (ORDER BY SUM(t.net_revenue) DESC) AS revenue_rank FROM fact_financial_transactions t JOIN dim_region r ON t.region_id=r.region_id GROUP BY r.region;\n-- QUERY: YoY Revenue Growth\nWITH m AS (SELECT period, year, month, SUM(net_revenue) revenue FROM fact_financial_transactions GROUP BY period, year, month) SELECT period, revenue, LAG(revenue, 12) OVER (ORDER BY period) prior_year_revenue, (revenue-LAG(revenue,12) OVER (ORDER BY period))/NULLIF(LAG(revenue,12) OVER (ORDER BY period),0)*100 yoy_growth_pct FROM m ORDER BY period;\n-- QUERY: Top Products Revenue\nSELECT p.product_name, p.category, SUM(t.net_revenue) net_revenue FROM fact_financial_transactions t JOIN dim_product p ON t.product_id=p.product_id GROUP BY p.product_name,p.category ORDER BY net_revenue DESC LIMIT 15;\n",
    "profitability_analysis.sql": "-- QUERY: Profit By Region\nSELECT * FROM vw_region_performance ORDER BY net_profit DESC;\n-- QUERY: Product Margin Ranking\nSELECT product_name, category, net_revenue, net_profit, net_margin_pct, RANK() OVER (ORDER BY net_margin_pct DESC) margin_rank FROM vw_product_profitability ORDER BY margin_rank;\n-- QUERY: Margin Deterioration Alerts\nWITH m AS (SELECT period, SUM(net_profit)/NULLIF(SUM(net_revenue),0)*100 margin FROM fact_financial_transactions GROUP BY period), c AS (SELECT period, margin, LAG(margin,3) OVER (ORDER BY period) old_margin FROM m) SELECT period, margin, old_margin, margin-old_margin AS margin_change FROM c WHERE margin-old_margin < -1.0;\n",
    "expense_analysis.sql": "-- QUERY: Expense By Department\nSELECT * FROM vw_department_expenses ORDER BY operating_expense DESC;\n-- QUERY: Expense Growth\nWITH m AS (SELECT period, SUM(operating_expense) expense FROM fact_financial_transactions GROUP BY period) SELECT period, expense, (expense-LAG(expense) OVER (ORDER BY period))/NULLIF(LAG(expense) OVER (ORDER BY period),0)*100 mom_expense_growth_pct FROM m;\n-- QUERY: Expense Anomaly Detection\nWITH m AS (SELECT period, SUM(operating_expense) expense FROM fact_financial_transactions GROUP BY period), s AS (SELECT AVG(expense) avg_expense, sqrt(AVG(expense*expense)-AVG(expense)*AVG(expense)) sd_expense FROM m) SELECT m.period, m.expense, (m.expense-s.avg_expense)/NULLIF(s.sd_expense,0) z_score FROM m CROSS JOIN s WHERE ABS((m.expense-s.avg_expense)/NULLIF(s.sd_expense,0)) > 1.5;\n",
    "budget_variance_analysis.sql": "-- QUERY: Budget Versus Actual By Month\nSELECT period, SUM(actual_revenue) actual_revenue, SUM(revenue_budget) revenue_budget, SUM(actual_profit) actual_profit, SUM(profit_budget) profit_budget FROM vw_budget_vs_actual GROUP BY period ORDER BY period;\n-- QUERY: Budget Variance By Department\nSELECT department, SUM(actual_expense) actual_expense, SUM(expense_budget) expense_budget, SUM(actual_expense)-SUM(expense_budget) expense_variance FROM vw_budget_vs_actual GROUP BY department ORDER BY expense_variance DESC;\n-- QUERY: Consecutive Periods Over Budget\nSELECT period, department, actual_expense, expense_budget, CASE WHEN actual_expense > expense_budget THEN 1 ELSE 0 END AS over_budget_flag FROM vw_budget_vs_actual ORDER BY department, period;\n",
    "forecast_analysis.sql": "-- QUERY: Forecast Accuracy\nSELECT * FROM vw_forecast_accuracy ORDER BY period;\n-- QUERY: Forecast Bias\nSELECT period, actual_revenue, revenue_forecast, revenue_forecast-actual_revenue AS forecast_bias FROM vw_forecast_accuracy ORDER BY period;\n",
    "advanced_financial_queries.sql": "-- QUERY: Rolling Three Month Revenue\nWITH m AS (SELECT period, SUM(net_revenue) revenue FROM fact_financial_transactions GROUP BY period) SELECT period, revenue, AVG(revenue) OVER (ORDER BY period ROWS BETWEEN 2 PRECEDING AND CURRENT ROW) rolling_3_month_average, SUM(revenue) OVER (ORDER BY period ROWS BETWEEN 11 PRECEDING AND CURRENT ROW) rolling_12_month_total FROM m;\n-- QUERY: Top 80 Percent Profit Products\nWITH p AS (SELECT product_name, net_profit FROM vw_product_profitability), ranked AS (SELECT product_name, net_profit, SUM(net_profit) OVER (ORDER BY net_profit DESC) cumulative_profit, SUM(net_profit) OVER () total_profit FROM p) SELECT product_name, net_profit, cumulative_profit/NULLIF(total_profit,0)*100 cumulative_profit_pct FROM ranked WHERE cumulative_profit/NULLIF(total_profit,0) <= .80 ORDER BY net_profit DESC;\n-- QUERY: Region Profitability Ranking\nSELECT region, net_revenue, net_profit, net_margin_pct, RANK() OVER (ORDER BY net_profit DESC) profit_rank FROM vw_region_performance;\n-- QUERY: Year To Date Comparisons\nWITH m AS (SELECT year, month, period, SUM(net_revenue) revenue, SUM(net_profit) profit FROM fact_financial_transactions GROUP BY year, month, period) SELECT year, month, period, SUM(revenue) OVER (PARTITION BY year ORDER BY month) ytd_revenue, SUM(profit) OVER (PARTITION BY year ORDER BY month) ytd_profit FROM m;\n",
}
for filename, content in queries.items():
    write(f"sql/{filename}", content)

write("requirements.txt", """
pandas>=2.0,<3.0
numpy>=1.24,<3.0
matplotlib>=3.7,<4.0
scikit-learn>=1.3,<2.0
statsmodels>=0.14,<1.0
joblib>=1.3,<2.0
faker>=20.0,<40.0
jupyter>=1.0,<2.0
pytest>=7.4,<9.0
""")
write("pyproject.toml", """
[tool.pytest.ini_options]
testpaths = ["tests"]
pythonpath = ["."]
addopts = "-q"

[project]
name = "financial-performance-analytics"
version = "1.0.0"
description = "Financial Performance Analytics and Executive BI Dashboard portfolio project"
requires-python = ">=3.10"
""")
write("Makefile", """
install:
\tpython -m pip install -r requirements.txt
data:
\tpython -m src.generate_financial_data
database:
\tpython -m src.create_database
analysis:
\tpython -m src.run_sql_analysis
forecast:
\tpython -m src.build_forecast
test:
\tpytest
pipeline:
\tpython -m src.run_pipeline
clean:
\tpython -c "from pathlib import Path; import shutil; [shutil.rmtree(p, ignore_errors=True) for p in [Path('data/raw'),Path('data/processed'),Path('data/forecasts'),Path('data/powerbi_exports'),Path('outputs'),Path('images/charts'),Path('models')]]"
""")
write(".gitignore", ".env\n.venv/\nvenv/\n__pycache__/\n.pytest_cache/\n.ipynb_checkpoints/\n*.pyc\noutputs/logs/*.log\n")
write(".env.example", "PROJECT_ENV=development\nRANDOM_SEED=42\n")
write("LICENSE", "MIT License\n\nCopyright (c) 2026\n\nPermission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files, to deal in the Software without restriction.\n")
write(".github/workflows/python-tests.yml", """
name: Python Tests
on:
  push:
  pull_request:
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: '3.11'
      - run: python -m pip install --upgrade pip
      - run: pip install -r requirements.txt
      - run: python -m src.run_pipeline
      - run: pytest
""")
write("powerbi/README.md", "# Power BI Implementation Notes\n\nUse CSV files in `data/powerbi_exports/`, recreate relationships from `reports/dashboard_design.md`, and add measures from `reports/powerbi_dax_measures.md`. No fake PBIX is included.\n")
write("README.md", """# Financial Performance Analytics & Executive BI Dashboard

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
""")

tests = {
    "tests/__init__.py": "",
    "tests/test_data_generation.py": """import pandas as pd\nfrom src.run_pipeline import generate_financial_data\nfrom src import config\n\ndef test_generation_reproducible():\n    generate_financial_data()\n    first = pd.read_csv(config.RAW_DIR / 'fact_financial_transactions.csv', nrows=20)\n    generate_financial_data()\n    second = pd.read_csv(config.RAW_DIR / 'fact_financial_transactions.csv', nrows=20)\n    pd.testing.assert_frame_equal(first, second)\n\ndef test_required_columns_exist():\n    fact = pd.read_csv(config.RAW_DIR / 'fact_financial_transactions.csv')\n    assert {'transaction_id','transaction_date','date_key','region_id','department_id','business_unit_id','product_id','gross_revenue','net_revenue','net_profit'}.issubset(fact.columns)\n    assert len(fact) >= 100_000\n""",
    "tests/test_data_validation.py": """import pandas as pd\nfrom src.run_pipeline import validate_data, clean_data\nfrom src import config\n\ndef test_validation_finds_issues():\n    summary = validate_data()\n    assert summary.issue_count.sum() > 0\n    assert (config.VALIDATION_DIR / 'rejected_records.csv').exists()\n\ndef test_clean_data_primary_keys_and_equations():\n    clean_data()\n    fact = pd.read_csv(config.PROCESSED_DIR / 'fact_financial_transactions.csv')\n    assert fact.transaction_id.is_unique\n    assert (fact.net_revenue >= 0).all()\n    assert ((fact.gross_revenue - fact.units_sold * fact.unit_price).abs() < 1.5).all()\n""",
    "tests/test_kpi_calculations.py": """from src.run_pipeline import calculate_financial_kpis\n\ndef test_kpi_calculations_have_expected_values():\n    monthly = calculate_financial_kpis()\n    assert len(monthly) == 36\n    assert monthly.net_revenue.sum() > 0\n    assert monthly.gross_margin_pct.notna().all()\n    assert 'rolling_12_month_revenue' in monthly.columns\n""",
    "tests/test_database.py": """import sqlite3\nimport pandas as pd\nfrom src.run_pipeline import create_database\nfrom src import config\n\ndef test_database_tables_created():\n    create_database()\n    assert config.DB_PATH.exists()\n    conn = sqlite3.connect(config.DB_PATH)\n    names = pd.read_sql_query(\"SELECT name FROM sqlite_master WHERE type IN ('table','view')\", conn).name.tolist()\n    conn.close()\n    assert 'fact_financial_transactions' in names\n    assert 'vw_executive_kpis' in names\n""",
    "tests/test_forecasting.py": """import numpy as np\nimport pandas as pd\nfrom src.run_pipeline import build_forecast\nfrom src import config\n\ndef test_forecast_outputs_valid():\n    evaluation = build_forecast()\n    forecast = pd.read_csv(config.FORECAST_DIR / 'six_month_financial_forecast.csv')\n    assert len(forecast) == 18\n    assert set(forecast.metric) == {'revenue', 'expense', 'profit'}\n    assert np.isfinite(forecast.forecast_value).all()\n    assert evaluation.selected_model.notna().all()\n""",
}
for path, content in tests.items():
    write(path, content)

notebook = {
    "cells": [
        {"cell_type": "markdown", "metadata": {}, "source": ["# Financial Performance Analysis\n", "Run after `python -m src.run_pipeline`."]},
        {"cell_type": "code", "execution_count": None, "metadata": {}, "outputs": [], "source": ["import pandas as pd\nfrom src import config\nmonthly = pd.read_csv(config.PROCESSED_DIR / 'monthly_financial_summary.csv')\nmonthly.head()"]},
        {"cell_type": "code", "execution_count": None, "metadata": {}, "outputs": [], "source": ["monthly[['net_revenue','gross_profit','operating_expense','net_profit']].sum()"]},
        {"cell_type": "code", "execution_count": None, "metadata": {}, "outputs": [], "source": ["pd.read_csv(config.FORECAST_DIR / 'six_month_financial_forecast.csv')"]},
        {"cell_type": "markdown", "metadata": {}, "source": ["## Final Recommendations\nReview generated reports and Power BI exports for executive presentation."]},
    ],
    "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"}, "language_info": {"name": "python", "version": "3.10"}},
    "nbformat": 4,
    "nbformat_minor": 5,
}
(ROOT / "notebooks/financial_performance_analysis.ipynb").write_text(json.dumps(notebook, indent=2), encoding="utf-8")

print(f"Project files created in {ROOT}")
