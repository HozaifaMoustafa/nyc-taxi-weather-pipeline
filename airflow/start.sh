#!/usr/bin/env bash
# Starts Airflow in one container. Good for a laptop, not for production.
set -euo pipefail

# Airflow keeps its own notes (runs, retries, logs) in a separate database on the same server.
/home/airflow/pipeline/bin/python - <<'PY'
import os

import psycopg

with psycopg.connect(
    host=os.environ["POSTGRES_HOST"],
    user=os.environ["POSTGRES_USER"],
    password=os.environ["POSTGRES_PASSWORD"],
    dbname=os.environ["POSTGRES_DB"],
    autocommit=True,
) as conn:
    if not conn.execute("SELECT 1 FROM pg_database WHERE datname = 'airflow'").fetchone():
        conn.execute("CREATE DATABASE airflow")
PY

airflow db migrate
# One slot: a load and a dbt build must never run at the same time.
airflow pools set warehouse 1 "Tasks that write to the warehouse, one at a time"
airflow pools set cloud 1 "Tasks that write to Databricks, one at a time"
exec airflow standalone
