.PHONY: setup up down seed-datasets run-eval export-scores transform dashboard pipeline test lint ci-eval reset help

SHELL := /bin/bash
ENV_FILE := .env

help:
	@echo "Agent Eval Platform — available targets:"
	@echo "  make setup          Generate Langfuse secrets, write .env"
	@echo "  make up             Start all Docker services"
	@echo "  make down           Stop all Docker services"
	@echo "  make seed-datasets  Create Langfuse datasets from JSON seed files"
	@echo "  make run-eval       Run full eval pipeline against mock agent"
	@echo "  make export-scores  Pull Langfuse scores → DuckDB"
	@echo "  make transform      dbt run + dbt test (quality metrics models)"
	@echo "  make dashboard      Start Evidence.dev dev server"
	@echo "  make pipeline       run-eval + export-scores + transform (daily run)"
	@echo "  make test           pytest"
	@echo "  make lint           ruff + black check"
	@echo "  make ci-eval        Run experiment against Langfuse dataset, fail on regression"
	@echo "  make reset          Tear down all volumes and start fresh"

setup:
	@echo "Generating Langfuse secrets..."
	@if [ -f $(ENV_FILE) ]; then echo ".env already exists — skipping. Delete it to regenerate."; exit 0; fi
	@NEXTAUTH_SECRET=$$(python3 -c "import secrets, base64; print(base64.b64encode(secrets.token_bytes(32)).decode())"); \
	 SALT=$$(python3 -c "import secrets, base64; print(base64.b64encode(secrets.token_bytes(16)).decode())"); \
	 ENCRYPTION_KEY=$$(python3 -c "import secrets; print(secrets.token_hex(32))"); \
	 sed \
	   -e "s|changeme-generate-with-openssl-rand-base64-32|$$NEXTAUTH_SECRET|g" \
	   -e "s|changeme-generate-with-openssl-rand-base64-16|$$SALT|g" \
	   -e "s|changeme-generate-with-openssl-rand-hex-32|$$ENCRYPTION_KEY|g" \
	   .env.example > $(ENV_FILE)
	@echo ".env written with generated secrets."
	@mkdir -p data

up:
	docker compose up -d
	@echo "Services starting... Langfuse UI available at http://localhost:3000 after ~60 seconds."

down:
	docker compose down

seed-datasets:
	python3 seeds/seed_langfuse_datasets.py

run-eval:
	python3 -m eval.runner

export-scores:
	python3 -m ingest.langfuse_exporter

transform:
	cd transform/quality_metrics && dbt run && dbt test

dashboard:
	cd dashboard && npx evidence dev --port 3001

pipeline: run-eval export-scores transform
	@echo "Pipeline complete. Open http://localhost:3001 for the dashboard."

test:
	pytest tests/ -v

lint:
	ruff check . && black --check .

ci-eval:
	python3 -m eval.runner --ci-mode
	@echo "CI eval passed — all score thresholds met."

reset:
	docker compose down -v
	rm -f data/quality_metrics.duckdb
	@echo "All volumes and local data cleared."
