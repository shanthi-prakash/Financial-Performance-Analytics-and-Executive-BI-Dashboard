import pandas as pd
from src.run_pipeline import generate_financial_data
from src import config

def test_generation_reproducible():
    generate_financial_data()
    first = pd.read_csv(config.RAW_DIR / 'fact_financial_transactions.csv', nrows=20)
    generate_financial_data()
    second = pd.read_csv(config.RAW_DIR / 'fact_financial_transactions.csv', nrows=20)
    pd.testing.assert_frame_equal(first, second)

def test_required_columns_exist():
    fact = pd.read_csv(config.RAW_DIR / 'fact_financial_transactions.csv')
    assert {'transaction_id','transaction_date','date_key','region_id','department_id','business_unit_id','product_id','gross_revenue','net_revenue','net_profit'}.issubset(fact.columns)
    assert len(fact) >= 100_000
