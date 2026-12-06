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

## Status
| Week | Topic | Status |
|---|---|---|
| 1 | Bash: layout + download script | in review |
| 2 | Git/GitHub | in progress |
| 3-20 | see `docs/progress.md` | planned |

Progress log and design decisions: [`docs/progress.md`](docs/progress.md)
