# nyc-taxi-weather-pipeline

[![CI](https://github.com/HozaifaMoustafa/nyc-taxi-weather-pipeline/actions/workflows/ci.yml/badge.svg?branch=hozaifa/main)](https://github.com/HozaifaMoustafa/nyc-taxi-weather-pipeline/actions/workflows/ci.yml)

**Business question:** how does weather (rain, temperature, wind) change NYC taxi demand, trip length, fares and tips across zones and hours?

**Answer so far** (43.6 million rides, November 2025 to October 2026): in rainy hours there are about **4% more trips** than in dry hours of the same month, weekday and hour, but the 95% range goes from -0.5% to +8.7%, so it could be nothing. In snow there are about **18% fewer** (range -38% to +5%). [How this was measured](docs/notes/week-16.md)

**[Open the dashboard](https://hozaifamoustafa.github.io/nyc-taxi-weather-pipeline/dashboard/)**

[![Dashboard: rain probably brings 4% more rides, snow probably 18% fewer](docs/dashboard/preview.png)](https://hozaifamoustafa.github.io/nyc-taxi-weather-pipeline/dashboard/)

A data-engineering capstone built week by week over a 23-week roadmap.

## Data sources (free, no API keys)
- [NYC TLC Yellow Taxi trips](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page) (monthly Parquet)
- [Taxi zone lookup CSV](https://d37ci6vzurychx.cloudfront.net/misc/taxi_zone_lookup.csv)
- [Open-Meteo historical weather API](https://open-meteo.com/en/docs/historical-weather-api) (hourly JSON)

## Target architecture (Week 19)
TLC Parquet + zone CSV + Open-Meteo → Python extract (Docker) → Databricks storage (partitioned Parquet) → Databricks SQL raw → dbt staging → dbt marts (star schema) → dbt tests → Databricks dashboard. PySpark on Databricks backfills 12 months; Airflow runs it monthly; GitHub Actions runs ruff + pytest.


## The data lake (Databricks)
| Layer | Where | What it holds |
|---|---|---|
| Bronze | `/Volumes/taxi_weather/raw/files/` | Source files, unchanged: `yellow/year=YYYY/month=MM/`, `weather/year=YYYY/month=MM/`, `zones/` |
| Silver | `taxi_weather.silver`: `trips`, `weather_hourly`, `zones` | Delta tables with checked types, impossible rows and double rides removed |
| Gold | `taxi_weather.gold` | The star schema and the dashboard table, built by dbt. How much each question reads: [Week 15](docs/notes/week-15.md) |

## Quickstart
```bash
scripts/download.sh            # latest published month (default 2026-09)
scripts/download.sh 2026 08    # a specific month: YEAR MONTH
```
Files land in `data/raw/` (gitignored), partitioned like `data/raw/yellow/year=2026/month=09/`. Safe to rerun: existing files are skipped.

Download the weather for the same month, load both into Postgres and run the queries (copy `.env.example` to `.env` first):
```bash
docker compose up -d --wait postgres
uv venv --python 3.12 .venv && uv pip install --python .venv -r requirements.txt
set -a; source .env; set +a
.venv/bin/python src/extract_weather.py --year 2026 --month 9
.venv/bin/python src/load.py --year 2026 --month 9        # files -> raw -> clean, safe to rerun
docker compose exec -T postgres psql -U taxi -d taxi < sql/analysis.sql
docker compose exec -T postgres psql -U taxi -d taxi < sql/weather_vs_trips.sql
```
If your database still has the Week 5 tables, run `DROP SCHEMA raw CASCADE;` once before `load.py`.

Build the star schema and its data tests with dbt (schema `analytics`), then open the docs site:
```bash
cd dbt
../.venv/bin/dbt build --profiles-dir . --select path:seeds path:models/staging \
  && ../.venv/bin/dbt build --profiles-dir . --select path:models/marts   # only if all checks pass
../.venv/bin/dbt docs generate --profiles-dir . && ../.venv/bin/dbt docs serve --profiles-dir .
```

Or let Airflow do all of it, every month (http://localhost:8080):
```bash
docker compose --profile airflow up -d --build
docker compose exec airflow airflow dags unpause taxi_weather_monthly
# past months: the run of 15 October handles July, and so on
docker compose exec airflow airflow backfill create --dag-id taxi_weather_monthly \
  --from-date 2026-10-15 --to-date 2026-12-16 --max-active-runs 3
```

Copy the raw files to Databricks (fill in the three `DATABRICKS_` values in `.env` first; Airflow does the upload every month):
```bash
.venv/bin/python src/setup_databricks.py                    # once
.venv/bin/python src/upload_raw.py --year 2026 --month 9
.venv/bin/python src/build_silver.py --year 2026 --month 9  # raw files -> clean tables
cd dbt   # the same star schema, now in the cloud
../.venv/bin/dbt build --profiles-dir . --target databricks --select path:seeds path:models/staging \
  && ../.venv/bin/dbt build --profiles-dir . --target databricks --select path:models/marts
```

Measure the effect of rain and snow with Spark on Databricks (the months must be in the silver tables), and test the job on your computer (needs Java 17 or newer):
```bash
.venv/bin/python src/run_spark_job.py --first-month 2025-11-01 --last-month 2026-10-01
uv venv --python 3.12 .venv-spark && uv pip install --python .venv-spark -r spark/requirements.txt
.venv-spark/bin/pytest spark/tests
```

Update both dashboards from the gold tables, then commit `docs/dashboard/index.html`:
```bash
.venv/bin/python src/export_dashboard.py
.venv/bin/python src/publish_databricks_dashboard.py
```

Run the checks that GitHub runs (Postgres must be up for the database tests):
```bash
uv pip install --python .venv -r requirements-dev.txt
.venv/bin/ruff check . && .venv/bin/pytest
```

## Status
| Week | Topic | Status |
|---|---|---|
| 1 | Bash: layout + download script | done |
| 2 | Git/GitHub | done |
| 3 | Python: profile a month of trips | done |
| 4 | Docker: Postgres + pgAdmin | done |
| 5 | SQL: load Postgres, 10 analysis queries | done |
| 6 | APIs: hourly weather from Open-Meteo | done |
| 7 | Loading: raw and clean layers, safe reruns | done |
| 8 | Testing and CI | done |
| 9 | Star schema design ([diagram](docs/star-schema.md)) | done |
| 10 | dbt: star schema, mart and data tests | done |
| 11 | Airflow: monthly run, retries, backfill | done |
| 12 | Data quality: checks, gate, GitHub alert | done |
| 13 | Cloud: raw files in Databricks | done |
| 14 | Data lake: silver tables, CSV vs Parquet | done |
| 15 | Cloud warehouse: star schema on Databricks | done |
| 16 | Spark: a full year, rain and snow | done |
| 17 | Dashboards: public page and Databricks | done |
| 18 | Side project: [live Wikipedia edits with Kafka](https://github.com/HozaifaMoustafa/live-wiki-edits) | in review |
| 19-20 | see `docs/progress.md` | planned |

Study notes per week: [`docs/notes/`](docs/notes/) (PDF: [Weeks 1-7](docs/notes/pdf/weeks-1-7.pdf), [Week 8](docs/notes/pdf/week-08.pdf), [Week 9](docs/notes/pdf/week-09.pdf), [Week 10](docs/notes/pdf/week-10.pdf), [Week 11](docs/notes/pdf/week-11.pdf), [Week 12](docs/notes/pdf/week-12.pdf), [Week 13](docs/notes/pdf/week-13.pdf), [Week 14](docs/notes/pdf/week-14.pdf), [Week 15](docs/notes/pdf/week-15.pdf), [Week 16](docs/notes/pdf/week-16.pdf), [Week 17](docs/notes/pdf/week-17.pdf), [Week 18](docs/notes/pdf/week-18.pdf))

Progress log and design decisions: [`docs/progress.md`](docs/progress.md)
