# Single-container production build: builds React/Vite SPA, installs Python + Delta + DuckDB + dbt,
# bootstraps deterministic synthetic seed on startup, and serves UI + API on one public URL.

# Stage 1: Build React frontend
FROM node:22-slim AS frontend-builder
WORKDIR /app/frontend
COPY frontend/package.json ./
RUN npm install --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# Stage 2: FastAPI + Delta Lake + DuckDB + dbt-core runtime
FROM python:3.12-slim
WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DBT_SEND_ANONYMOUS_USAGE_STATS=false \
    PORT=8000

RUN apt-get update && apt-get install -y --no-install-recommends git curl && rm -rf /var/lib/apt/lists/*

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY offerpulse/ ./offerpulse/
COPY dbt_offerpulse/ ./dbt_offerpulse/
COPY databricks/ ./databricks/
COPY airflow/ ./airflow/
COPY infra/ ./infra/
COPY --from=frontend-builder /app/frontend/dist ./frontend/dist

EXPOSE 8000
CMD ["sh", "-c", "uvicorn offerpulse.api:app --host 0.0.0.0 --port ${PORT:-8000}"]
