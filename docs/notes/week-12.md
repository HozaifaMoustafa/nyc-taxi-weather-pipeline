# Week 12 notes: data quality

**What was done:** 15 checks now stand between the loaded data and the star schema. If one fails, the pipeline stops, the dashboard keeps the last good data, and a GitHub issue is opened.
**Files:** `dbt/models/staging/_staging.yml`, `dbt/tests/generic/`, `dbt/models/staging/stg_load_summary.sql`, `airflow/dags/alerts.py`

## The ideas
- **Code tests and data tests.** Week 8 asks "is my code right?" with invented data. This week asks "is today's data right?" with the real data, on every run.
- **Gate.** A step that must pass before the next one starts.
- **Fail fast.** Stop at the first sign of bad data. A late dashboard is better than a wrong one.
- **Threshold.** Real data always has a few odd rows. Some checks allow none (an unknown zone), others allow a normal share (rejected trips are 7 to 8% every month, so 15% means trouble).
- **Completeness.** Not only "are the rows right?" but "are they all here?" Every day needs trips and every hour needs weather.
- **Alert.** It says what failed, for which month and what to do. The same failure opens one issue, not twenty.

## What we check
| Question | Checks |
|---|---|
| Do the codes exist? | pickup zone (also: is it filled?), dropoff zone, payment type |
| Are the numbers possible? | fare, tip, distance, temperature, rain, speed and duration |
| Is it complete? | every day has trips, every hour has weather, no hour twice, not too many rejected trips |
| Does the known pattern hold? | the passenger count is missing only for flex fare trips (found in Week 5) |

## The surprise
We expected `dbt build` to stop by itself when a check fails. It did not: a trip with an unknown zone still reached the star schema. dbt holds a table back only if that table reads everything the failed check reads, and this check also reads the zones. So the gate is now a separate step that runs first.

## Three pieces of code to understand
1. The last line of the DAG: `... >> load >> check_data >> dbt_build`.
2. `dbt/tests/generic/share_at_most.sql`: a check with a threshold.
3. `test_each_check_catches_its_own_problem` in `tests/test_dbt.py`: one kind of damage per check.

## Good to know
- `check_data` looks at all loaded months. One bad month stops the star schema for every month until it is repaired.
- We did not use the dbt-expectations package: our three small checks do the job without another dependency.
- We did not use dbt source freshness. It warns when a table has not been loaded for a while, but our loads run just before the check, so it would always pass.

The 10 questions are in the PDF: [`pdf/week-12.pdf`](pdf/week-12.pdf).
