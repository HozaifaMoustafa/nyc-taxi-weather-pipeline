# Week 11 notes: Airflow

**What was done:** one Airflow DAG runs the whole pipeline every month: download trips and weather, load them, build the star schema.
**Files:** `airflow/dags/taxi_weather_monthly.py`, `airflow/Dockerfile`, `airflow/start.sh`, `airflow/tests/test_dag.py`

## The ideas
- **Orchestrator.** The conductor of an orchestra: it plays no instrument, but says who plays and when. Airflow starts our scripts; the work stays in the scripts.
- **DAG.** Tasks and the order between them, without circles.
- **Task.** One step that can succeed, fail or be tried again on its own.
- **Schedule.** Ours is 06:00 on the 15th of every month. TLC publishes late, so the December run handles September.
- **Retry.** Try again after a wait. The right wait depends on what failed.
- **Backfill.** Run the schedule for dates in the past.
- **Pool.** A limited number of seats. Ours has one, so a load and a dbt build never run at the same time.
- **Idempotent, again.** Retries and backfills run things twice. That is safe only because of the work in Week 7.

## What went wrong, and what it taught
The free weather API answered: "Daily API request limit exceeded. Please try again tomorrow." My first design had two faults:
1. It retried after 5, 10 and 20 minutes. That cannot help against a daily limit. Downloads now wait 1, 2, 4, 8 and 16 hours.
2. It allowed one run at a time, so the waiting month blocked the others. Now three runs may be open, and the pool protects the database.

July arrived on the second try, after the limit was reset.

## A third month changed the answer
With August and September, rain went with 10.1% more trips. With July added it is 4.0%, and July alone is -3.6%. The code did not change; there was simply more data. A result that moves this much is not ready to be called a finding.

## Three pieces of code to understand
1. The last line of the DAG: `[download_trips, extract_weather] >> load >> dbt_build`.
2. `data_month`: turns the date of the run into the month of data.
3. `PATIENT`: different retries for other people's servers.

## Good to know
- This setup keeps everything in one container. It is right for a laptop, not for a company.
- Airflow must be running at 06:00 on the 15th. If it was off, it starts the latest missed run when it comes back.

The 10 questions are in the PDF: [`pdf/week-11.pdf`](pdf/week-11.pdf).
