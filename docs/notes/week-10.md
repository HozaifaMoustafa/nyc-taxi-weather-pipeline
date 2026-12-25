# Week 10 notes: dbt

**What was done:** the star schema from Week 9 is now real. One command, `dbt build`, creates 10 models and 2 seed tables, and runs 16 data tests on 6.6 million trips.
**Folder:** `dbt/`

## The ideas
- **dbt.** You write a `SELECT`. dbt creates the table, in the right order, and tests it.
- **Model.** One `.sql` file with one `SELECT`. The file name becomes the table name.
- **`ref()`.** How one model names another. dbt reads these names and works out the order by itself.
- **Source.** A table dbt reads but does not build. Ours come from `src/load.py`.
- **Seed.** A small CSV kept in git, such as the holidays and the payment names.
- **Layers.** Staging renames and tidies. Marts hold the star schema and the tables for dashboards.
- **Materialization.** View: a saved question, stored nowhere. Table: rebuilt in full each time. Incremental: only the new part is rebuilt.
- **Data test.** A question that should return no rows, such as "which keys appear twice?"

## The incremental fact table
Building all trips takes about 40 seconds. When nothing new was loaded, it takes 1. dbt compares when a month was loaded with when it was last built, and replaces only the months that changed.

The first build cannot test this, because everything is new. Our automatic test runs dbt four times, and it caught a mistake that broke only the second run.

## Why version 1 and not version 2
dbt 2 is the default for new projects, but it does not officially support Postgres yet. We use 1.12 and will look again in Week 15, when the project moves to Databricks.

## Three pieces of code to understand
1. `dbt/models/marts/fact_trips.sql`: the `is_incremental()` block.
2. `dbt/models/marts/mart_hourly_demand_weather.sql`: the `cross join` that keeps hours with 0 trips.
3. `tests/test_dbt.py`: from fake files to the finished star schema.

The 10 questions are in the PDF: [`pdf/week-10.pdf`](pdf/week-10.pdf).
