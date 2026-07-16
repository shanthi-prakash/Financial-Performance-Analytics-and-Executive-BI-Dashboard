from src.run_pipeline import calculate_financial_kpis

def test_kpi_calculations_have_expected_values():
    monthly = calculate_financial_kpis()
    assert len(monthly) == 36
    assert monthly.net_revenue.sum() > 0
    assert monthly.gross_margin_pct.notna().all()
    assert 'rolling_12_month_revenue' in monthly.columns
