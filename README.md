# Rain, cabs and fares

[![CI](https://github.com/HozaifaMoustafa/nyc-taxi-weather-pipeline/actions/workflows/ci.yml/badge.svg?branch=hozaifa/main)](https://github.com/HozaifaMoustafa/nyc-taxi-weather-pipeline/actions/workflows/ci.yml)

**Does weather change how New York takes taxis?** A data pipeline that turns monthly taxi files and hourly weather into an answer, on a laptop and in the cloud.

| | Rides, against dry hours of the same month, weekday and hour | 95% range |
|---|---|---|
| Rain | **probably 4% more** | -0.5% to +8.7% |
| Snow | **probably 18% fewer** | -38.3% to +4.6% |

43.6 million yellow taxi rides, November 2025 to October 2026. Neither answer is certain, and the dashboard says so. [How it was measured](docs/notes/week-16.md)

[![The dashboard: rain probably brings 4% more rides, snow probably 18% fewer](docs/dashboard/preview.png)](https://hozaifamoustafa.github.io/nyc-taxi-weather-pipeline/dashboard/)

**[Open the dashboard](https://hozaifamoustafa.github.io/nyc-taxi-weather-pipeline/dashboard/)**

## How it works
![Architecture: sources, a pipeline on a computer and in the cloud, and dashboards](docs/architecture.png)

The same dbt project builds the star schema on Postgres and on Databricks. For five months, all counts and sums were compared: they are identical.

## Try it
You need Docker and [uv](https://docs.astral.sh/uv/). No account and no key. About three minutes from an empty folder to a star schema with 3.6 million rides:
```bash
git clone -b hozaifa/main https://github.com/HozaifaMoustafa/nyc-taxi-weather-pipeline && cd nyc-taxi-weather-pipeline
cp .env.example .env && set -a && source .env && set +a
uv venv --python 3.12 .venv && uv pip install --python .venv -r requirements.txt
docker compose up -d --wait postgres

scripts/download.sh 2026 09
.venv/bin/python src/extract_weather.py --year 2026 --month 9
.venv/bin/python src/load.py --year 2026 --month 9
(cd dbt && ../.venv/bin/dbt build --profiles-dir .)
docker compose exec -T postgres psql -U taxi -d taxi < sql/weather_vs_trips.sql
```
Airflow, Databricks, Spark and the dashboards: [`docs/running.md`](docs/running.md)

## What I would point at in an interview
- **194,489 rides were in the source twice,** once with a price agreed up front (flex fare) and once as a normal meter trip. A search for exact copies found nothing. [Week 9](docs/notes/week-09.md)
- **The weather was one hour off, without an error.** The API used the winter clock for September. [Week 6](docs/notes/week-06.md)
- **A failed check did not stop bad data.** dbt built the table anyway, so the checks are now a gate of their own. [Week 12](docs/notes/week-12.md)
- **The answer got smaller with more data:** +10% after two months, +4% after a year, now with a range. [Week 16](docs/notes/week-16.md)
- **One question, two databases, two answers:** when 1 am happens twice in November, Postgres and Databricks choose differently. [Week 14](docs/notes/week-14.md)

## Decisions
| Decision | Why |
|---|---|
| Load a month by replacing it | A rerun gives the same result, so retries and backfills are safe |
| Checks before the star schema | A late dashboard is better than a wrong one |
| Weather joins on UTC hours | The local hour is not unique when the clocks change |
| Star schema with dbt | One set of models for two databases, tested on every run |
| Databricks Free Edition | Storage, SQL, Spark and dashboards without a bank card |
| Public page with totals only | Nobody needs an account, and no single trip can be traced |

## What it costs
Nothing. The data is free, GitHub Actions is free for public repositories, and Databricks Free Edition has a daily limit instead of a bill. On a paid cloud, the amount of data read would matter: sorting the big table cut one question from 38 MB to 5 MB. [Week 15](docs/notes/week-15.md)

## Limits
- Yellow taxis only: no Uber or Lyft trips, except those that yellow taxis drove for them.
- One weather point, Central Park, stands for the whole city.
- The ranges cover luck in the choice of days, not events, strikes or holidays.
- Airflow runs in one container. That is right for a laptop, not for a company.

## More
[Study notes and PDFs for every week](docs/notes/README.md) · [Progress log with all decisions and mistakes](docs/progress.md) · [Star schema](docs/star-schema.md) · Side project: [live Wikipedia edits with Kafka](https://github.com/HozaifaMoustafa/live-wiki-edits)

Data: [NYC Taxi and Limousine Commission](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page), [Open-Meteo](https://open-meteo.com/en/docs/historical-weather-api)
