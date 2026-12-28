# Running everything

The short way is in the [README](../README.md). This page has every step. All commands start in the main folder of the project.

You need Docker, [uv](https://docs.astral.sh/uv/) and about 10 GB of free disk space. Tested on Linux; on Windows, use WSL.

## 1. One month on your computer
```bash
cp .env.example .env
sed -i "s/^AIRFLOW_UID=.*/AIRFLOW_UID=$(id -u)/" .env   # Linux: Airflow may then write to data/
uv venv --python 3.12 .venv && uv pip install --python .venv -r requirements-dev.txt
docker compose up -d --wait postgres
set -a; source .env; set +a

scripts/download.sh 2026 09                               # trips and zones, about 65 MB
.venv/bin/python src/extract_weather.py --year 2026 --month 9
.venv/bin/python src/load.py --year 2026 --month 9        # files -> raw -> clean
docker compose exec -T postgres psql -U taxi -d taxi < sql/analysis.sql
```
Every step is safe to repeat. Files land in `data/raw/`, which git ignores.

## 2. The star schema
```bash
(cd dbt
../.venv/bin/dbt build --profiles-dir . --select path:seeds path:models/staging \
  && ../.venv/bin/dbt build --profiles-dir . --select path:models/marts   # only if all checks pass
../.venv/bin/dbt docs generate --profiles-dir . && ../.venv/bin/dbt docs serve --profiles-dir .)
```

## 3. Airflow does it every month
```bash
docker compose --profile airflow up -d --build            # then open http://localhost:8080
docker compose exec airflow airflow dags unpause taxi_weather_monthly
# one month by hand
docker compose exec airflow airflow dags trigger taxi_weather_monthly --conf '{"month": "2026-09"}'
# past months: the run of 15 October handles July, and so on
docker compose exec airflow airflow backfill create --dag-id taxi_weather_monthly \
  --from-date 2026-10-15 --to-date 2026-12-16 --max-active-runs 3
```
Without a Databricks key, the cloud steps are skipped. For a GitHub issue after a failure, fill in the two `GITHUB_ALERT_` values in `.env`.

## 4. The cloud
Create a free account at [Databricks](https://signup.databricks.com/) (Free Edition, no bank card), fill in the three `DATABRICKS_` values in `.env` and load it again with `set -a; source .env; set +a`.
```bash
.venv/bin/python src/setup_databricks.py                    # once
.venv/bin/python src/upload_raw.py --year 2026 --month 9    # files -> bronze
.venv/bin/python src/build_silver.py --year 2026 --month 9  # bronze -> silver
(cd dbt
../.venv/bin/dbt build --profiles-dir . --target databricks --select path:seeds path:models/staging \
  && ../.venv/bin/dbt build --profiles-dir . --target databricks --select path:models/marts)
```

## 5. The effect of rain and snow
The months must be in the silver tables.
```bash
.venv/bin/python src/run_spark_job.py --first-month 2025-11-01 --last-month 2026-10-01
.venv/bin/python src/export_dashboard.py                    # the public page; commit docs/dashboard/index.html
.venv/bin/python src/publish_databricks_dashboard.py        # the dashboard inside Databricks
```

## 6. The tests
```bash
.venv/bin/ruff check . && .venv/bin/pytest                  # Postgres must be running
uv venv --python 3.12 .venv-spark && uv pip install --python .venv-spark -r spark/requirements.txt
.venv-spark/bin/pytest spark/tests                          # needs Java 17 or newer
```
The DAG tests need Airflow and run on GitHub: see `.github/workflows/ci.yml`.

## Clean up
```bash
docker compose --profile airflow down -v                    # stops everything and deletes the database
```
