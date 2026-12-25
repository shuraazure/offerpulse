.PHONY: install dev test lint build up-airflow diagrams clean

install:
	python -m pip install --upgrade pip
	pip install -r requirements.txt -r requirements-dev.txt
	cd frontend && npm install --no-audit --no-fund

dev:
	uvicorn offerpulse.api:app --reload --port 8000

test:
	DBT_SEND_ANONYMOUS_USAGE_STATS=false pytest -v

lint:
	ruff check offerpulse tests airflow

build:
	cd frontend && npm run build

up-airflow:
	docker compose --profile airflow up --build

diagrams:
	python scripts/generate_excalidraw.py
	python scripts/generate_layer_diagrams.py

clean:
	rm -rf data dbt_offerpulse/target dbt_offerpulse/dbt_packages frontend/dist
