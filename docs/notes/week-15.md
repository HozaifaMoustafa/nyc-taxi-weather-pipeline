# Week 15 notes: the cloud data warehouse

**What was done:** the star schema from Week 10 now also exists in Databricks, built by the same dbt project. We measured how much data each question reads.
**Files:** `dbt/macros/dialects.sql`, `dbt/profiles.yml`, `dbt/models/`, `airflow/dags/taxi_weather_monthly.py`

## The ideas
- **Cloud data warehouse.** A database for questions over many rows. Storage and computing are separate: the data lies there all the time, the engine runs only while we ask.
- **Bytes scanned.** The amount of data a question has to read. Many cloud warehouses charge for reading or for running time, so reading less is cheaper and faster.
- **Column pruning.** Ask for one column and only that column is read. This is why `SELECT *` is expensive.
- **Clustering.** Rows that are asked for together are stored together. Then the engine can skip whole files.
- **Target.** One dbt project, several places to build: `dbt build` for Postgres, `dbt build --target databricks` for the cloud.
- **Macro.** A small piece of reusable SQL. Ours hide the differences between the two systems.

## How much is read (9,924,303 trips, measured by Databricks)
| Question | Read before | Read after | What changed |
|---|---:|---:|---|
| Trips from JFK on one day | 38.2 MB, 24 files | 5.2 MB, 1 file | Table clustered by date and zone |
| Average fare | 343.4 MB, all columns | 14.8 MB | Only the column we need |
| Trips by zone | 4.7 MB, fact table | 0.7 MB | The small mart table |

The "before" of the first line is a copy with the rows shuffled, made for this comparison and deleted again. Our table is small, so the times were all below two seconds. With a thousand times more data the same shares would matter a lot.

## Same results?
The number of trips, all sums and even a checksum of all 9.9 million ride keys are equal in Postgres and Databricks.

## The test that failed only sometimes
One test failed once and then passed again. We did not run it again and forget it. The database log said **deadlock**: two workers each waited for the other. Both were rebuilding a view, and a third view stood on top of both.

The third view is now a table, and a new test checks that no view reads another view. A test that fails sometimes is telling you something real.

## Three pieces of code to understand
1. `date_key` in `dbt/macros/dialects.sql`: one name, two dialects.
2. `liquid_clustered_by` in `dbt/models/marts/fact_trips.sql`.
3. `test_no_view_reads_another_view` in `tests/test_dbt.py`.

The 10 questions are in the PDF: [`pdf/week-15.pdf`](pdf/week-15.pdf).
