import sqlite3
import pandas as pd
from src.run_pipeline import create_database
from src import config

def test_database_tables_created():
    create_database()
    assert config.DB_PATH.exists()
    conn = sqlite3.connect(config.DB_PATH)
    names = pd.read_sql_query("SELECT name FROM sqlite_master WHERE type IN ('table','view')", conn).name.tolist()
    conn.close()
    assert 'fact_financial_transactions' in names
    assert 'vw_executive_kpis' in names
