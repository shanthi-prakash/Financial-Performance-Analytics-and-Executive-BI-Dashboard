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
