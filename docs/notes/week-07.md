# Week 7 notes: loading, layers and idempotency

**What was done:** August and September 2026 (7.2 million trips, 1,464 weather hours) loaded into Postgres in two layers. Loading a month twice gives exactly the same data.
**Files:** `src/load.py`, `sql/schema.sql`, `sql/clean_trips.sql`, `sql/clean_weather.sql`, `sql/weather_vs_trips.sql`

## The ideas
- **ETL and ELT.** ETL cleans the data before loading it. ELT loads it first and cleans it inside the database. This project does ELT, which is also how dbt works.
- **Raw and clean layers.** Raw is what the source sent. Clean has the right types and no impossible rows. If a rule changes, rebuild clean from raw.
- **Idempotent.** Running it twice gives the same result as running it once. Think of a lift button: pressing it again changes nothing.
- **Two ways to get there:**
  - *Replace the partition:* empty the month and refill it. Good for trips, which have no id.
  - *Upsert (`INSERT ... ON CONFLICT DO UPDATE`):* insert, or update if the key exists. Good for weather, where the hour is the key.
- **Partition.** One table stored as one piece per month. Reloading August never touches September.
- **`numeric` for money.** `double precision` stores 0.1 only approximately, so cents drift. `numeric` is exact.

## Time zones, part 2
Trips are in New York time and weather is in UTC. We turn the trip's hour into UTC and join on that. Joining on local time breaks in November, when 1 am happens twice: each trip in that hour would match two weather rows and be counted twice.

## What the data said
A plain average says rain means **fewer** trips: 4,394 an hour against 4,550. But rainy hours are not spread evenly over the week. Compared with dry hours of the same month, weekday and hour, rain goes with **10.1% more** trips. The first number was mixing the effect of rain with the effect of the time.

Be careful with this result: it covers two months and 160 rainy hours. The effect was 18% in August and 5% in September, and it counts trips made, not people looking for a taxi. The card tip rate barely changed (22.4% in rain, 22.1% dry). A full year (Week 16) will tell us more. (Numbers corrected in Week 9, when rides recorded twice were removed.)

## Three pieces of code to understand
1. `empty_partition` in `src/load.py`: replaces one month only.
2. `date_trunc('hour', pickup_at) AT TIME ZONE 'America/New_York'` in `sql/clean_trips.sql`.
3. The `slots` step in `sql/weather_vs_trips.sql`: compares like with like.

## Check yourself
1. What does idempotent mean, and why does Airflow need it?
2. Why upsert weather but replace trips?
3. Why keep raw if clean is what we query?
4. What goes wrong in November if you join on local time?
5. Why did the plain average give the wrong answer about rain?

<details><summary>Answers</summary>

1. A second run gives the same result. Airflow retries failed tasks, so a task may run twice.
2. An upsert needs a key to recognise a row. Weather has the hour; trips have no id.
3. Cleaning rules change. Raw lets you rebuild clean without downloading again.
4. 1 am happens twice, so trips match two weather rows and are counted twice.
5. It compared different times of the week. Rain happened to fall more in quieter hours.
</details>
