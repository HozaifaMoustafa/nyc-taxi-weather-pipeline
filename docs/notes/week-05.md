# Week 5 notes: SQL & PostgreSQL

**What was done:** loaded 265 zones and 3,876,044 trips (September 2026) into Postgres, then answered 10 questions with SQL.
**Files:** `sql/schema.sql`, `src/load.py` (called `load_raw.py` in Week 5), `sql/analysis.sql`

## The ideas
- **Raw layer.** The first tables copy the source exactly, bad rows included. If a cleaning rule turns out wrong, the original is still there.
- **COPY, not INSERT.** `COPY` streams many rows in one command. Inserting 3.9 million rows one by one would be far slower.
- **Transaction.** Emptying and refilling the tables is one step: it all happens or none of it does. A crash halfway leaves the old data.
- **JOIN.** Trips store a zone number; the zones table has the name. The join puts them together.
- **CTE (`WITH`).** A named step inside a query, so you can read it from top to bottom.
- **Window function.** `GROUP BY` turns many rows into one. A window function keeps every row and adds a value beside it, such as a rank (`RANK`) or the previous row (`LAG`).
- **Index.** Like the index of a book. It made a one-day query about 3x faster, but Postgres ignores it for the whole month because it needs nearly every page anyway.

## Three pieces of code to understand
1. `load_raw_trips` in `src/load.py`: reads the file in batches, so memory stays small.
2. Query 6: the rank is calculated in one step and filtered in the next, because `WHERE` runs before window functions.
3. `pickup_at >= '2026-09-01' AND pickup_at < '2026-10-01'`: this keeps all of 30 September (the same idea is now in `sql/clean_trips.sql`). `BETWEEN '2026-09-01' AND '2026-09-30'` would lose almost all of that day.

## Check yourself
1. Why keep rows with negative fares in the raw table?
2. What is the difference between `GROUP BY` and a window function?
3. When does an index not help?
4. Why does cash show a tip of 0, and what does that do to an "average tip"?
5. What happens to the old data if the load crashes halfway?

<details><summary>Answers</summary>

1. Raw is the evidence. Cleaning rules change, and you can only re-run them if the original rows are still there.
2. `GROUP BY` returns one row per group; a window function returns every row with an extra value.
3. When the query needs a large share of the table. Reading it all in order is then cheaper.
4. TLC records card tips only. Including cash makes the average look lower than it is, so use card trips.
5. Nothing: the transaction is rolled back.
</details>
