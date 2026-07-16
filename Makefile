install:
	python -m pip install -r requirements.txt
data:
	python -m src.generate_financial_data
database:
	python -m src.create_database
analysis:
	python -m src.run_sql_analysis
forecast:
	python -m src.build_forecast
test:
	pytest
pipeline:
	python -m src.run_pipeline
clean:
	python -c "from pathlib import Path; import shutil; [shutil.rmtree(p, ignore_errors=True) for p in [Path('data/raw'),Path('data/processed'),Path('data/forecasts'),Path('data/powerbi_exports'),Path('outputs'),Path('images/charts'),Path('models')]]"
