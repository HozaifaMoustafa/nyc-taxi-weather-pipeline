# Week 9 notes: the star schema

**What was done:** designed the tables that dashboards will read: one fact table and four dimensions. While checking the design on real data, we found rides recorded twice and removed them.
**Files:** `docs/star-schema.md`, `docs/star-schema.dbml`, `sql/clean_trips.sql`

## The ideas
- **Fact table.** What happened, with numbers you can add up: fare, tip, distance. Long and narrow.
- **Dimension.** The words around the numbers: which zone, which day, what weather. Short and descriptive.
- **Star.** One fact in the middle, dimensions around it, one join to each.
- **Grain.** What one row means. Decide it first, in one sentence: "one row is one taxi ride".
- **Surrogate key.** An id we make because the source has none, or because its id is not reliable.
- **Role-playing dimension.** One table used for two jobs: `dim_zone` is both pickup and dropoff.
- **SCD (slowly changing dimension).** What to do when a description changes. Type 1 overwrites it. Type 2 keeps the old row and adds a new one.

## The discovery
The grain says one row is one ride. The data disagreed. In August and September, 194,489 rides were there twice: once as flex fare and once as a normal meter trip, with the same vendor, times, zones, distance and fare. TLC does not seem to document this, so it is our conclusion from the data.

Looking for exact copies had found nothing, because the two rows differ in payment type and total. We now keep the flex fare row.

It changed our results a little: 3,557,256 clean trips in September instead of 3,667,015, and 10.1% more trips in the rain instead of 10.6%.

## Three pieces of code to understand
1. The `NOT EXISTS` in `sql/clean_trips.sql`: drop a trip if its flex fare twin exists.
2. `test_ride_recorded_twice_is_counted_once` in `tests/test_load.py`.
3. The five `ref` lines in `docs/star-schema.dbml`: the arms of the star.

The 10 questions are in the PDF: [`pdf/week-09.pdf`](pdf/week-09.pdf).
