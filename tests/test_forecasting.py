import numpy as np
import pandas as pd
from src.run_pipeline import build_forecast
from src import config

def test_forecast_outputs_valid():
    evaluation = build_forecast()
    forecast = pd.read_csv(config.FORECAST_DIR / 'six_month_financial_forecast.csv')
    assert len(forecast) == 18
    assert set(forecast.metric) == {'revenue', 'expense', 'profit'}
    assert np.isfinite(forecast.forecast_value).all()
    assert evaluation.selected_model.notna().all()
