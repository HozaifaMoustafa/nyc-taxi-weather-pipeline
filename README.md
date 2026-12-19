# nyc-taxi-weather-pipeline

**Business question:** how does weather (rain, temperature, wind) change NYC taxi demand, trip length, fares and tips across zones and hours?

A data-engineering capstone built week by week over a 23-week roadmap.

## Data sources (free, no API keys)
- [NYC TLC Yellow Taxi trips](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page) (monthly Parquet)
- [Taxi zone lookup CSV](https://d37ci6vzurychx.cloudfront.net/misc/taxi_zone_lookup.csv)
- [Open-Meteo historical weather API](https://open-meteo.com/en/docs/historical-weather-api) (hourly JSON)

## Target architecture (Week 19)
TLC Parquet + zone CSV + Open-Meteo → Python extract (Docker) → GCS data lake (partitioned Parquet) → BigQuery raw → dbt staging → dbt marts (star schema) → dbt tests → Looker Studio. PySpark backfills 12 months; Airflow runs it monthly; GitHub Actions runs ruff + pytest.

## Quickstart
```bash
scripts/download.sh            # latest published month (default 2026-09)
scripts/download.sh 2026 08    # a specific month: YEAR MONTH
```
Files land in `data/raw/` (gitignored), partitioned like `data/raw/yellow/year=2026/month=09/`. Safe to rerun: existing files are skipped.

```bash
uv venv --python 3.12 .venv && uv pip install --python .venv -r requirements-dev.txt
.venv/bin/python src/profile_trips.py                      # month from config/settings.toml
.venv/bin/python src/profile_trips.py --year 2026 --month 8
.venv/bin/pytest -q && .venv/bin/ruff check .
```
The profiler writes `data/profiles/.../profile.json` and a reproducible 10k-row `data/samples/.../sample.parquet`.

## Status
| Week | Topic | Status |
|---|---|---|
| 1 | Bash: layout + download script | done |
| 2 | Git/GitHub | done |
| 3 | Python: profile one month of trips | in review |
| 4-20 | see `docs/progress.md` | planned |

Progress log and design decisions: [`docs/progress.md`](docs/progress.md)
