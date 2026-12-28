# Progress log

One entry per week: date, what was built, decisions made.

## Week 1: Bash (2026-12-06)
**Built:** `scripts/download.sh [YEAR] [MONTH]` downloads the zone CSV and one month of yellow trips into `data/raw/` (defaults to 2026-09, the latest published month).

**How it stays safe:** `set -euo pipefail`; skips existing files; downloads to `data/.tmp/` and renames only after the HTTP status is 200 and the content passes a check (Parquet `PAR1` markers at both ends, CSV `LocationID` header); a `trap` deletes the temp file on any exit.

**Verified:** run 1 downloaded 2 files (65 MB trips + 12 KB zones, exit 0). Rerun skipped both, checksums and mtimes identical. Unpublished month (2026-10) fails cleanly with exit 1; bad month (`13`, `abc`) is rejected; `9` and `09` both work.

**Decisions / findings:**
- TLC files are ~60-67 MB per month, not 50 MB.
- A month that is not published yet returns **HTTP 403** (not 404) from CloudFront; the script treats 403 and 404 as "not published".
- Latest published month on 2026-12-06 is **2026-09** (Jun-Sep return 200, Oct returns 403).
- Bug found by testing: the first version created an empty `month=10/` folder when a download failed. Fixed by staging in `data/.tmp/` and creating the partition folder only just before the final `mv`.
- `shellcheck` is not installed (optional, `sudo apt install shellcheck`); not required for the done-when check.

## Study notes (2026-12-07)
Added `docs/weeks-1-2-summary.pdf`: what was built in Weeks 1-2, the new concepts (idempotency, atomic writes, exit codes, partitioning, PR flow), commands worth remembering, findings, how to reuse them, and a prioritised reading guide (MIT Missing Semester shell pages, crontab.guru, GitHub Hello World, plus optional practice).

## Week 2: Git/GitHub (2026-12-06)
**Built:** git repo on `main`, `.gitignore` (data, env files, venv, credentials), `.env.example`, README stub, this log, empty layout folders (`.gitkeep`).

**Decisions (made at project setup, later weeks depend on them):**
- **Location:** `~/projects/nyc-taxi-weather-pipeline` on ext4, standalone repo. The study folder is on NTFS (permission and Docker bind-mount quirks) and already inside another repo.
- **Python 3.12** pinned in `.python-version`. System Python is 3.14, but dbt-bigquery does not list 3.14 yet.
- **Paths are Hive-partitioned:** `data/raw/yellow/year=YYYY/month=MM/`, month zero-padded. The cloud storage will use the same layout (Week 14).
- **Month parameter:** `YEAR MONTH` everywhere (bash positional, Python `--year/--month`, Airflow data interval).
- **Config:** secrets in `.env` (gitignored, template in `.env.example`); non-secret settings in `config/settings.toml` (Week 3).
- **Log format:** `UTC-ISO-timestamp | LEVEL | component | message`, to stderr.
- **Time zone:** TLC timestamps are NYC local time; request weather in UTC and convert to New York time (changed in Week 6; the original plan was `timezone=America/New_York`).
- **Branching:** `main` stays working; one `feat/weekNN-*` branch + PR per week; conventional commits.

## Week 3: Python profiling (2026-12-08)
**Built (by hand):** `src/profile_trips.py --year --month` (row count; type, nulls, min and max per column; seeded 10k-row sample into `data/sample/`), `requirements.txt` (`pyarrow==26.0.1`), uv venv on Python 3.12.

**Verified:** 2026-09 has 3,876,044 rows and 21 columns. The sample fingerprint is identical across reruns. `--month 13` exits 2; a month that is not downloaded exits 1.

**Data-quality findings (input for Weeks 7 and 12):**
- Pickup and dropoff times range from 2009-01-01 to 2026-10-07 in the September file.
- `trip_distance` max is 232,644.8 miles.
- Money columns go negative (`fare_amount` -1800.0 to 9999.7).
- `passenger_count`, `RatecodeID`, `store_and_fwd_flag`, `congestion_surcharge` and `Airport_fee` each have 1,190,413 nulls; not yet checked whether they are the same rows.

**Decisions:**
- Raw files are never edited; cleaning happens in code (Week 7).
- Branches are per person: `hozaifa/main` plus `hozaifa/weekNN-*` (replaces `feat/weekNN-*`).
- `src/common/` and `config/settings.toml` are deferred until a second Python script needs them (Week 6).

## Week 4: Docker (2026-12-12 to 2026-12-14)
**Built (by hand):** `docker-compose.yml` with Postgres 18 and pgAdmin 9.19.0, each with a named volume (`pgdata`, `pgadmin_data`); ports bound to `127.0.0.1` (Postgres 5432, pgAdmin 8000); Postgres healthcheck; pgAdmin waits for it. Passwords live in `.env` (gitignored); `.env.example` has placeholders.

**Also built:** `Dockerfile` (python:3.12-slim, curl, pinned requirements installed before the code so the layer is cached, `src/` and `scripts/` copied in) and `.dockerignore` (`.git`, `.venv`, `.env*`, `data/`).

**Verified:** persistence test passed (table and row survived `docker compose down` then `up -d`). pgAdmin registered the server with host `postgres`. The `taxi-scripts` image runs `profile_trips.py` against the bind-mounted `data/` and reproduces the Week 3 sample byte for byte (sha256 `81c297ef...`).

**Decisions / findings:**
- Postgres 18 images keep data under `/var/lib/postgresql` (the volume mounts there, not at `.../data`).
- pgAdmin host port is 8000 (the plan said 8080); host `postgres` is the service name, not `localhost`.
- Postgres and pgAdmin read their passwords only on first start (empty volume). Changing `.env` later needs `docker compose down -v` (this deletes the data).
- Data is bind-mounted into the container (`-v "$PWD/data:/app/data"`), never baked into the image; `--user "$(id -u):$(id -g)"` keeps written files owned by the host user.
- File must be named `Dockerfile` (case-sensitive on Linux).
- Docker here has no `buildx`, so the legacy builder prints a deprecation warning; works for now, installing `docker-buildx` is a system-wide change to decide later.

**Idea for Weeks 13-14 (no paid tools):** try an S3-compatible object store locally in place of paid cloud storage. MinIO was the candidate, but its community edition is archived (see below), so compare alternatives before choosing. Databricks is not free either. Decide at Week 13. **Decided on 2026-12-25: Databricks Free Edition, see the end of this log.**

## Week 5: SQL & PostgreSQL (2026-12-22)
**Built:** `sql/schema.sql` (schema `raw`, tables `zones` and `trips`, one index), `src/load_raw.py --year --month` (streams the zone CSV and one month of Parquet into Postgres with `COPY`), `sql/analysis.sql` (10 queries: joins, CTEs, `FILTER`, `CASE`, `RANK`, `LAG`, moving average, median).

**Verified:** 265 zones and 3,876,044 trips loaded, equal to the Parquet row count; a second run gives the same counts. All 10 queries run without errors. A crash simulated in the middle of a load leaves the old data in place. A month that is not downloaded exits 1. Tested on Postgres 16 outside Docker; still to run on the Week 4 Postgres 18 container.

**Findings (September 2026):**
- Week 3 question answered: the 1,190,413 nulls are the same rows in all five columns, and they are exactly the `payment_type = 0` (flex fare) trips. The Week 12 test should allow nulls only there.
- 3,667,015 trips (94.6%) pass the basic filters in `good_trips`.
- Manhattan has 87% of pickups. The busiest zone is Upper East Side South; JFK is third.
- Demand peaks at 20:00 and is lowest at 04:00. Average speed falls to 9.5 mph at 15:00, against 21.1 mph at 05:00.
- Card trips tip 22% of the fare. Cash shows 0 because TLC does not record cash tips, so tip analysis must use card trips only.

**Decisions / findings:**
- Raw tables mirror the source: no cleaning, no foreign keys. Cleaning is Week 7.
- The load is one transaction (`TRUNCATE` + `COPY`), so the tables hold one month at a time. Several months side by side is Week 7.
- The loader stops if the Parquet columns change, instead of loading values into the wrong place.
- The index on `pickup_at` makes a one-day query about 3x faster (about 180 ms to 60 ms) and costs 82 MB. For the whole month Postgres ignores it and scans the table, because it needs nearly every row anyway.
- `requirements.txt` gained `psycopg`, so the `taxi-scripts` image must be rebuilt.

## Week 6: APIs with Python (2026-12-25)
**Built:** `src/extract_weather.py --year --month` saves one month of hourly weather from the Open-Meteo archive as raw JSON in `data/raw/weather/year=/month=/`. Uses `httpx` (timeouts) and `tenacity` (retries). `src/common/log.py` now holds the shared log setup, as planned in Week 3.

**Verified:** September 2026 saved with 720 complete hours; a rerun skips it. With a fake server: 503, 429 and a timeout are retried, a constant 500 stops after 5 tries, a 400 is not retried. An unfinished month exits 1 and saves nothing. `profile_trips.py` still runs after the log change.

**Decisions / findings:**
- **Time zone bug avoided:** with `timezone=America/New_York`, the API used the winter offset (GMT-5) for September, so all 720 hours were one hour off. The script requests UTC; Week 7 converts to New York time.
- A New York month is not always days x 24 hours: March 2026 has 743 and November 721.
- One weather point (Central Park) stands for the whole city. Good enough for city-wide demand, weaker for single zones.
- `config/settings.toml` is still not needed: the script has only a few constants.

Study notes for each week are in `docs/notes/`.

## Week 7: Data loading (2026-12-25)
**Built:** `src/load.py --year --month` (replaces `load_raw.py`) loads trips and weather into `raw`, then into `clean` with fixed types. Trips tables are partitioned by month; weather is upserted by hour. `sql/weather_vs_trips.sql` is the first answer to the project question.

**Verified on the Week 4 Postgres 18 container:** August (3,336,716 raw, 3,163,148 clean trips, 744 weather hours) and September (3,876,044 raw, 3,667,015 clean, 720 hours) side by side. Reloading September leaves every clean row identical (same fingerprint) and August untouched. A crash simulated mid-load changes nothing. Every trip finds its weather hour. The 10 Week 5 queries also run on Postgres 18.

**Decisions / findings:**
- Trips: replace the month's partition, because TLC gives no id. Weather: `ON CONFLICT` on the hour.
- Clean drops trips outside the month, with zero or negative duration, distance or fare, or 100 miles and more. Refunds are therefore not in clean.
- Join on UTC hours, not local ones: in November 1 am happens twice and would double-count trips.
- **Rain (at least 0.5 mm in the hour):** 10.6% more trips than dry hours of the same month, weekday and hour; the plain average wrongly says 2.9% fewer. Preliminary: two months, 160 rainy hours, 19% in August but 5% in September. The card tip rate is the same (20.7%).
- Tables made by the Week 5 script must be dropped once (`DROP SCHEMA raw CASCADE;`), because `raw.trips` is now partitioned.
- Every week's study notes also become a phone-sized PDF in one design: see `docs/notes/pdf/README.md`.

## Week 8: Testing & CI (2026-12-25)
**Built:** 26 pytest tests (`tests/`) and a GitHub Actions workflow (`.github/workflows/ci.yml`) that runs ruff and pytest on every push. The weather script is tested with a fake API (`httpx.MockTransport`), the loader with a real Postgres 18.

**Verified:** the first CI run passed in 27 seconds. Eight bugs planted one at a time (New York time in the API call, retrying every error, no completeness check, local time read as UTC, next month's first hour let in, refunds kept, month not emptied, half a load committed) were all caught.

**Decisions:**
- Database tests use their own database, `taxi_test`, created and dropped for each test; the real tables are never touched.
- Without Postgres those tests are skipped on a laptop but fail in CI, so a skipped test cannot look like a passed one.
- The main test month is November 2026, because 1 am happens twice.
- `profile_trips.py` has no tests: it only prints a report.

## Week 9: Dimensional modeling (2026-12-25)
**Built:** the star schema design: `docs/star-schema.dbml` (source), `docs/star-schema.png` (ERD) and `docs/star-schema.md` (decisions). One fact table, four dimensions; the grain is one taxi ride.

**Problem found and fixed: rides recorded twice.** 194,489 clean trips in August and September (2.8%) had a twin: one row as flex fare (`payment_type = 0`), one as a normal meter trip, equal in vendor, times, zones, distance and fare. This is inferred from the data; no TLC note about it was found. `sql/clean_trips.sql` now keeps only the flex fare row, with two new tests (28 in total).

**Corrected results (these replace the Week 5 and Week 7 numbers):**
| | Before | Now |
|---|---:|---:|
| Clean trips, August | 3,163,148 | 3,078,418 |
| Clean trips, September | 3,667,015 | 3,557,256 |
| Rain effect, same month, weekday and hour | +10.6% | +10.1% |
| Rain effect, August / September | 19% / 5% | 18% / 5% |
| Rain effect, plain average | -2.9% | -3.4% |
| Card tips, share of fare, September | 22.1% | 23.1% |

The main findings hold: demand peaks at 20:00, and Manhattan has 87% of pickups. JFK is now the second busiest zone.

**Verified:** the September and August counts were confirmed by a separate PyArrow calculation. Vendor, times, zones, distance and fare identify every clean trip except one pair, which differs in the total, so the total is part of `trip_key`. Every trip has a zone at both ends.

**Also fixed:** `load.py` had lost its `ANALYZE` step in Week 7, so queries right after a load could be very slow.

## Week 10: dbt (2026-12-25)
**Built:** the dbt project in `dbt/`: 4 staging views, the star schema (`fact_trips` incremental, 4 dimensions), `mart_hourly_demand_weather`, 2 seeds (payment types, US holidays 2025-2026) and 16 data tests. `dbt docs generate` makes the docs site.

**Verified on August and September (6,635,674 trips):** `dbt build` passes 28 of 28 steps in about 70 seconds. With nothing new, the fact table takes 1 second instead of 39. After reloading September only that month is rebuilt. The rain effect calculated from the mart is 10.1%, equal to Week 9. `tests/test_dbt.py` checks first build, no change, new month and corrected month on tiny data; 29 tests in total.

**Decisions:**
- dbt Core 1.12, not 2: version 2 does not officially support Postgres yet. Look again in Week 15 with Databricks.
- Cleaning stays in `src/load.py`; staging models only rename.
- `fact_trips` replaces whole months (`delete+insert` on `source_month`) when `raw.weather.loaded_at` is newer than `built_at`. Load and dbt must run one after the other, not at the same time; Airflow will do that in Week 11.
- The mart keeps hours with 0 trips and stores sums, so averages can be combined correctly.
- A new year needs its holidays in `dbt/seeds/us_holidays.csv`; the date test fails if it is forgotten.

**Problems found and fixed:**
- The second dbt run failed although the first passed: a `ref` inside `is_incremental()` needs a `depends_on` hint.
- `load.py` ran `ANALYZE` too late, so removing double rides could take many minutes. It now runs right after the raw load (under 1 minute per month).

## Plan change: Databricks instead of Google Cloud (2026-12-25)
Weeks 13-17 move from Google Cloud to **Databricks Free Edition**. Nothing is built yet; this is the plan.

| Week | Before | Now |
|---|---|---|
| 13 | GCP project, service account, GCS bucket | Databricks workspace, access and secrets, raw files uploaded |
| 14 | Partitioned Parquet in GCS | Partitioned Parquet and Delta tables in Databricks storage |
| 15 | BigQuery, dbt on BigQuery | Databricks SQL, dbt on Databricks |
| 16 | PySpark, results to BigQuery | PySpark on Databricks, 12 months |
| 17 | Looker Studio | Databricks dashboard |

**Why:**
- Free Edition needs no bank card; Cloud Storage needs a billing account.
- The BigQuery sandbox works without a card but does not allow DML, which the incremental `fact_trips` needs, and its tables expire within 60 days.
- Storage, SQL, Spark and dashboards are in one place.

**Limits to remember:**
- Free Edition is not for commercial use, so Paradox data (Week 20) must not go there.
- It has a daily compute quota, and inactive accounts may be deleted. The code and the raw download scripts can rebuild everything.
- It teaches less about cloud basics (IAM, budgets, buckets). The Week 13 notes will cover them.

**Test first in Week 13:** can the loader and dbt connect to Free Edition from outside? If not, run them inside Databricks.

## Week 11: Orchestration with Airflow (2026-12-26 to 2026-12-27)
**Built:** the DAG `taxi_weather_monthly` (Airflow 3.4.1 in Docker): trips and weather are downloaded side by side, then `load.py`, then `dbt build`. It runs at 06:00 on the 15th and handles the month three months earlier. `docker compose --profile airflow up -d --build` starts it.

**Verified:** a backfill of July, August and September is green, 12 of 12 tasks. Two warehouse tasks never ran at the same time. A manual run for a chosen month works too. 11 DAG tests run in their own CI job.

**Problems found and fixed:**
- The weather API refused July: "Daily API request limit exceeded". Retries after 5, 10 and 20 minutes could not help, so downloads now wait 1, 2, 4, 8 and 16 hours. July succeeded on the second try, a few hours later, after Airflow had also been stopped and started again.
- With `max_active_runs=1` the waiting month blocked the others. It is now 3, and a pool with one slot protects the warehouse.

**The rain result changed with a third month (9,924,303 trips):**
| Month | Rainy hours | Trips against dry hours of the same weekday and hour |
|---|---:|---:|
| July | 98 | -3.6% |
| August | 66 | +18.3% |
| September | 94 | +4.6% |
| All | 258 | +4.0% (was +10.1% with two months) |

Without the weekends of 4 July and Labor Day: July +1.0%, September -2.9%, all +3.8%. The effect is small and not stable; a few unusual days move it a lot. No conclusion before the full year in Week 16.

## Week 12: Data quality (2026-12-27)
**Built:** 15 checks on the staging models, a `check_data` step in the DAG between `load` and `dbt_build`, and `airflow/dags/alerts.py`, which opens a GitHub issue when a task fails for good. With the 16 checks on the marts, dbt now runs 31.

**Verified:** all checks pass on July, August and September (9.9 million trips, about 18 seconds). In Airflow, with a separate database and a fake GitHub: a good month passed; the same month with one trip from zone 999 stopped at `check_data`, `dbt_build` did not run and the star schema kept its 30 good trips; two failures opened one issue; the repaired file passed. Automatic tests damage the data in 11 ways, and each time exactly the right check fails. No real GitHub issue has been opened yet: that needs a token.

**Decisions / findings:**
- **A plain `dbt build` does not protect the star schema.** The failed zone check did not stop `fact_trips`, because dbt only holds back tables that read everything the check reads. The gate is a separate step.
- `check_data` has no retries: waiting does not repair data.
- Limits come from the real data: rejected trips are 6.8 to 8.2% a month (limit 15%), impossible speeds or durations about 0.02% (limit 0.1%).
- Issues are public like the repository, so they contain only the step, the month, the names of failed checks and the run.
- Without `GITHUB_ALERT_REPO` and `GITHUB_ALERT_TOKEN` in `.env`, failures are only in the Airflow log.

## Week 13: Cloud fundamentals with Databricks (2026-12-27)
**Built:** `src/setup_databricks.py` (catalog `taxi_weather`, schema `raw`, volume `files`), `src/upload_raw.py --year --month` (trips, weather and zones, unchanged and with the same folders) and the step `upload_raw` in the Airflow DAG.

**Verified on Databricks Free Edition:** Airflow uploaded July, August and September. Databricks counts 10,742,869 trips, exactly as many as `raw.trips` in Postgres, month by month. The size of every file is checked after the upload. The question from the plan is answered: scripts can connect from outside.

**Decisions / findings:**
- The REST API cannot create a catalog in Free Edition; the SQL command `CREATE CATALOG` can.
- `databricks-sdk` writes signed upload links to the log at level INFO. They work like a key for a short time, so `setup_logging` silences the library; a test checks it.
- The upload runs beside the local load, so a problem in the cloud does not stop the local star schema. Without `DATABRICKS_HOST` the step is skipped (exit code 99).
- The token opens the whole workspace and should be replaced before it expires. A company would use a service principal with fewer rights.
- Only the catalog `taxi_weather` belongs to this project; other catalogs in the workspace are not touched.

## Week 14: Data lake and file formats (2026-12-27)
**Built:** the silver layer in Databricks: `silver.trips`, `silver.weather_hourly` and `silver.zones` as Delta tables, built from the raw files by `src/build_silver.py --year --month` with the same rules as Postgres. New Airflow step `build_silver`, after `upload_raw`. `src/compare_formats.py` compares CSV and Parquet.

**Verified:** July, August and September have 9,924,303 trips and 2,208 weather hours. The number of trips and the sums of fare, tip, total, distance, UTC hour and the filled passenger counts equal `clean.trips` in Postgres exactly, month by month. Building a month takes about 12 seconds, and a rerun changes nothing. The Airflow run for September is green.

**CSV against Parquet (September):** CSV 441 MB and 279 ms to read one column; Parquet 81 MB and 13 ms. Zipped CSV is small (75 MB) but slow (1,059 ms).

**Decisions / findings:**
- Delta tables, not plain Parquet folders: `REPLACE WHERE` swaps a month in one step. The raw files stay in `year=/month=` folders. Iceberg tables work in Free Edition too, but we do not need them.
- `silver.trips` uses `CLUSTER BY (pickup_at)` instead of partitions; monthly partitions would be small.
- **The hour that happens twice:** for 1 am on 1 November Postgres gives 06:00 UTC and Databricks 05:00. The SQL takes the second hour in both, so the weather join is the same.
- The cleaning rules now exist twice, in `sql/clean_trips.sql` and `sql/databricks_silver.sql`. Change both together until the project uses only one system.

## Week 15: Cloud data warehouse (2026-12-27)
**Built:** the dbt project now builds the star schema on both systems: `dbt build` (Postgres) and `dbt build --target databricks` (catalog `taxi_weather`, schema `gold`). `dbt/macros/dialects.sql` holds the differences. New Airflow steps `check_data_cloud` and `dbt_build_cloud`; the pool `cloud` lets one task at a time write to Databricks.

**Verified:** on Databricks all 15 checks and all 22 mart steps pass. Trips, sums, the mart, the dates and a checksum of all 9,924,303 trip keys equal Postgres. Building the fact table takes 17 seconds, and 5 when nothing changed. The Airflow run for September is green in all nine steps, on both systems.

**Data read, measured by Databricks (query history):**
| Question | Before | After |
|---|---:|---:|
| One zone on one day: shuffled copy, then clustered by date and zone | 38.2 MB, 24 files | 5.2 MB, 1 file |
| Average fare: all columns, then one column | 343.4 MB | 14.8 MB |
| Trips by zone: fact table, then mart | 4.7 MB | 0.7 MB |

**Decisions / findings:**
- dbt Core 1.12 stays. Version 2 supports Databricks, but the project and its tests also need Postgres.
- `databricks-sdk` is held below 0.158 because `dbt-databricks` needs that.
- New table `silver.loaded_months` tells dbt which months are new, like `raw.weather.loaded_at` in Postgres.
- **Deadlock found:** a dbt test failed once in many runs. dbt rebuilt two views at the same time while a third view read both. `stg_load_summary` is now a table, and a test checks that no view reads another view.
- GitHub cannot reach Databricks, so CI only checks that the models can be read for that target. The SQL itself is tested by running it there.
- **The upload broke after changing a library version.** The older `databricks-sdk` sends big files in parts through signed links to another server, which our network does not allow, and it does not fall back. `upload_raw.py` now uses the documented Files API with one request per file: simpler, faster (6 seconds instead of 17), and without signed links. The fake in the tests did not notice the change; the Airflow run did.

## Week 16: Spark and a full year (2026-12-27)
**Built:** November 2025 to October 2026 in Databricks (46,431,943 source rows, 43,598,300 clean rides). `spark/rain_effect.py` runs there as a serverless job, sent by `src/run_spark_job.py`: hourly demand per zone as Parquet (`/Volumes/taxi_weather/gold/files/hourly_zone_demand/`, one folder per month) and the table `gold.weather_effect`.

**Answer to the project question, full year:**
| Weather | Hours | Change in trips | 95% range |
|---|---:|---:|---|
| Rain, 0.5 mm an hour or more | 544 | +4.1% | -0.5% to +8.7% |
| Snow | 188 | -18.2% | -38.3% to +4.6% |

Compared with dry hours (under 0.1 mm) of the same month, weekday and hour; the range comes from 1,000 random selections of days. Neither range excludes zero. This replaces the earlier numbers (+10.6%, +10.1%, +4.0%), which had no range.

**Cleaning rules changed (both systems):**
- One row per ride, whatever the payment type. In one week of May 2026, 15,954 rides are in the source twice as flex fare.
- Flex fare rides with a fare of zero or less but a positive total stay, with an unknown fare (259,615 in the year, 249,694 of them in November 2025). About 78,000 more in November have a total that is not positive either; they are still left out.
- July, August and September now have 3,289,680, 3,079,347 and 3,558,079 clean trips.

**Verified:** all 12 months pass 16 checks; every ride has its own key; mart, Parquet files and fact table have the same number of trips. For five months, including November and May, the numbers and sums in Postgres and Databricks are identical. The Spark tests invent a month with a known effect and check that the job finds it.

**Decisions / findings:**
- `request_source` exists only since June 2026, so `load.py` accepts files without it.
- The limit for rejected trips is now 12% (was 15%): normal is 4 to 8% over the year, and November would have passed the old limit with 13%.
- The mart has a new column `trips_with_fare`, because the average fare must not count rides with an unknown fare.
- The full year is only in Databricks. Postgres keeps a few months for tests and comparison.
- The Spark job is not part of the monthly DAG: it answers a question about a year and is started by hand.

## Week 17: Dashboards (2026-12-27)
**Built:** a public page (`docs/dashboard/`, built by `src/export_dashboard.py` from the gold tables) and a dashboard inside Databricks (`src/publish_databricks_dashboard.py`, name "NYC taxi trips and weather"). Both show rides, rides per day, average fare, card tip, rides per day and hour, pickup places, and the effect of rain and snow with its range. Both can be filtered by period and borough.

**Verified:** all charts of the page add up to the same 43,598,300 rides, or it is not built. Rides, average fare ($21.58) and card tip (21.9%) are equal on the page and in Databricks. The page was checked on desktop and phone sizes. The queries of all Databricks widgets run; how that dashboard looks can only be checked by a person who is signed in.

**Decisions:**
- Two dashboards: a Databricks dashboard needs an account, and the README needs a link that everyone can open.
- The page contains only totals per day, hour and zone, so it needs no key and no server. To update it: run the export and commit `index.html`. A test fails if the template was changed without building the page again.
- The Databricks dashboard uses the rights of the person who looks at it. Publishing gives nobody new access.
- The page is served by GitHub Pages from the folder `docs/` of `hozaifa/main`. This has to be switched on once in the repository settings.

## Week 18: Streaming with Kafka (2026-12-27)
**Built:** a side project in its own repository, [`live-wiki-edits`](https://github.com/HozaifaMoustafa/live-wiki-edits): the live feed of Wikipedia edits, a Python producer, Kafka 4 with a topic of three partitions, consumers in a group, Postgres and SQL views.

**Verified:** in a live run of 90 seconds, 1,860 edits were sent and 1,860 rows stored, although one of two consumers was killed. Kafka gave its partition to the other one after 10 seconds. The median delay from edit to table was 0.9 seconds. Automatic tests kill a consumer during 40,000 edits, and crash one between the database commit and the Kafka commit; the counts are exact both times.

**Decisions:**
- Write to Postgres first, commit the Kafka offset second, and ignore known event ids: at least once from Kafka, once in the table.
- User names, page titles and comments are dropped in the producer and never stored.
- The taxi pipeline stays batch: its files come once a month.

## Week 19: Finishing the capstone (2026-12-28)
**Built:** a new README (answer, dashboard, architecture, quick start, findings, decisions, costs, limits), `docs/running.md` with every command, `docs/architecture.svg`, an index of the study notes and a script for a 3-minute demo video. The video itself has to be recorded.

**Verified with a fresh clone and an empty database:** the quick start works without changes and takes 2 minutes 20 seconds to a star schema with 3,558,079 rides. All 52 tests pass there. Airflow runs September without a Databricks account and skips the cloud steps.

**Found and fixed:** on Linux, Airflow could not write to `data/`, because `AIRFLOW_UID` was explained only in a comment of `.env.example`. The step is now part of the instructions.
