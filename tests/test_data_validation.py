import pandas as pd
from src.run_pipeline import validate_data, clean_data
from src import config

def test_validation_finds_issues():
    summary = validate_data()
    assert summary.issue_count.sum() > 0
    assert (config.VALIDATION_DIR / 'rejected_records.csv').exists()

def test_clean_data_primary_keys_and_equations():
    clean_data()
    fact = pd.read_csv(config.PROCESSED_DIR / 'fact_financial_transactions.csv')
    assert fact.transaction_id.is_unique
    assert (fact.net_revenue >= 0).all()
    assert ((fact.gross_revenue - fact.units_sold * fact.unit_price).abs() < 1.5).all()
