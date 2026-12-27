# Week 16 notes: Spark and a full year

**What was done:** a year of trips (November 2025 to October 2026, 46.4 million rows, 43.6 million clean rides) is in Databricks. A PySpark job turned it into hourly demand per zone and measured the effect of rain and snow, including how sure we can be.
**Files:** `spark/rain_effect.py`, `src/run_spark_job.py`, `spark/tests/`, `sql/clean_trips.sql`, `sql/databricks_silver.sql`

## The ideas
- **Spark.** An engine that splits a job over many computers. We write what we want once; Spark decides who does which part.
- **Lazy.** Spark waits. `filter` and `groupBy` only make a plan (transformations). `write` or `show` starts the work (actions).
- **Shuffle.** Moving rows between computers so that equal keys meet, for a join or a `groupBy`. Usually the slowest part.
- **Serverless job.** We send a file, Databricks finds the computers and stops them afterwards.
- **When Spark is worth it.** Our trips would fit in one good database. Spark earned its place in step 3, where a year is calculated 1,001 times.

## The answer to the project question
| Weather | Hours | Change in trips | 95% range |
|---|---:|---:|---|
| Rain (0.5 mm an hour or more) | 544 | +4.1% | -0.5% to +8.7% |
| Snow | 188 | -18.2% | -38.3% to +4.6% |

Compared with dry hours (less than 0.1 mm) of the same month, weekday and hour. Hours with a little drizzle are in neither group. So: rain probably brings a few more trips, but zero is still possible. Snow probably brings fewer, but we have only 188 hours of it.

In Week 7, two months said +10.6%. The full year says about 4%, and tells us how much to trust it.

**How the range is made (bootstrap).** Take the year and pick its days again at random, some twice, some not at all. Calculate the answer. Do this 1,000 times. If the answers stay close together, we know something. The middle 95% is the range.

**What it does not include.** The range covers luck in the choice of days. It does not cover things we did not measure, like events or strikes. We also did not try other limits for "rain" until the result looked better: whoever searches long enough always finds something.

## A year is not three months, times four
The older months had problems the first three did not:
- **A new column:** `request_source` exists only since June 2026. The loader now accepts files without it.
- **Broken fares:** in November 2025 about 347,000 flex fare rides have a fare below zero, but normal distances and mostly a positive total. We had thrown them away as refunds. The 250,000 with a positive total are back, with the fare marked as unknown.
- **Another kind of double ride:** in one week of May 2026, 15,954 rides are there twice, both times as flex fare. The rule is now "one row per ride", whatever the payment type.

We found them because one number looked odd: November lost 13% of its trips, the months around it 4 to 6%. The automatic check had a limit of 15% and would have stayed silent. Now that we know a full year (4 to 8%), the limit is 12%.

## Three pieces of code to understand
1. `with_replicas` in `spark/rain_effect.py`: 1,001 copies of the year, each with its own random days.
2. `effects` in the same file: compares each wet hour with its dry partners.
3. `test_finds_the_effect_we_put_in`: we invent rain with exactly +20% and check that the job finds 20%.

The 10 questions are in the PDF: [`pdf/week-16.pdf`](pdf/week-16.pdf).
