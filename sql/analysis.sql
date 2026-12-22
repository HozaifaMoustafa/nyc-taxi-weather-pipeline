-- Week 5: 10 analysis queries on raw.trips and raw.zones.
-- Run: docker compose exec -T postgres psql -U taxi -d taxi < sql/analysis.sql

-- Queries 3-10 read this view: September 2026 trips without the obvious bad rows.
-- TEMP means it disappears when the session ends. Week 7 builds a real clean layer.
CREATE TEMP VIEW good_trips AS
SELECT *
FROM raw.trips
WHERE pickup_at >= '2026-09-01'
  AND pickup_at <  '2026-10-01'      -- half-open range: keeps all of 30 September
  AND dropoff_at > pickup_at
  AND trip_distance > 0
  AND trip_distance < 100
  AND fare_amount > 0;

\echo '1. How many rows are suspicious?  (count with FILTER)'
SELECT count(*)                                                 AS trips,
       count(*) FILTER (WHERE pickup_at <  '2026-09-01'
                           OR pickup_at >= '2026-10-01')        AS outside_month,
       count(*) FILTER (WHERE fare_amount < 0)                  AS negative_fare,
       count(*) FILTER (WHERE trip_distance = 0)                AS zero_distance,
       (SELECT count(*) FROM good_trips)                        AS good_trips
FROM raw.trips;

\echo '2. Which payment types have the null passenger counts?  (GROUP BY)'
SELECT payment_type,
       count(*)                                        AS trips,
       count(*) FILTER (WHERE passenger_count IS NULL) AS null_passengers,
       count(*) FILTER (WHERE passenger_count IS NULL
                          AND ratecode_id IS NULL
                          AND store_and_fwd_flag IS NULL
                          AND congestion_surcharge IS NULL
                          AND airport_fee IS NULL)     AS all_five_null
FROM raw.trips
GROUP BY payment_type
ORDER BY payment_type;

\echo '3. Busiest pickup zones  (JOIN)'
SELECT z.zone, z.borough, count(*) AS trips
FROM good_trips t
JOIN raw.zones z ON z.location_id = t.pu_location_id
GROUP BY z.location_id, z.zone, z.borough
ORDER BY trips DESC
LIMIT 10;

\echo '4. Demand by hour of day  (EXTRACT)'
SELECT extract(hour FROM pickup_at)::int  AS hour,
       count(*)                           AS trips,
       round(avg(fare_amount)::numeric, 2) AS avg_fare
FROM good_trips
GROUP BY hour
ORDER BY hour;

\echo '5. Tips by payment type  (CASE)'
SELECT CASE payment_type
           WHEN 0 THEN 'flex fare'
           WHEN 1 THEN 'credit card'
           WHEN 2 THEN 'cash'
           WHEN 3 THEN 'no charge'
           WHEN 4 THEN 'dispute'
           ELSE 'other'
       END                                                         AS payment,
       count(*)                                                    AS trips,
       round(avg(tip_amount)::numeric, 2)                          AS avg_tip,
       round((100 * sum(tip_amount) / sum(fare_amount))::numeric, 1) AS tip_pct_of_fare
FROM good_trips
GROUP BY payment
ORDER BY trips DESC;

\echo '6. Top 3 pickup zones in each borough  (CTE + RANK)'
WITH zone_trips AS (
    SELECT z.borough, z.zone, count(*) AS trips
    FROM good_trips t
    JOIN raw.zones z ON z.location_id = t.pu_location_id
    WHERE z.borough NOT IN ('Unknown', 'N/A')
    GROUP BY z.location_id, z.borough, z.zone
),
ranked AS (
    SELECT *, rank() OVER (PARTITION BY borough ORDER BY trips DESC) AS place
    FROM zone_trips
)
SELECT borough, place, zone, trips
FROM ranked
WHERE place <= 3               -- a window result cannot be filtered in its own SELECT
ORDER BY borough, place;

\echo '7. Trips per day, change from the day before, 7-day average  (LAG, moving window)'
WITH daily AS (
    SELECT pickup_at::date AS day, count(*) AS trips
    FROM good_trips
    GROUP BY day
)
SELECT day,
       to_char(day, 'Dy')                      AS weekday,
       trips,
       trips - lag(trips) OVER (ORDER BY day)  AS change,
       round(avg(trips) OVER (ORDER BY day
             ROWS BETWEEN 6 PRECEDING AND CURRENT ROW)) AS avg_7_days
FROM daily
ORDER BY day;

\echo '8. Most common routes  (joining the same table twice)'
SELECT pu.zone AS pickup, dz.zone AS dropoff, count(*) AS trips,
       round(avg(t.fare_amount)::numeric, 2) AS avg_fare
FROM good_trips t
JOIN raw.zones pu ON pu.location_id = t.pu_location_id
JOIN raw.zones dz ON dz.location_id = t.do_location_id
GROUP BY pu.location_id, pu.zone, dz.location_id, dz.zone
ORDER BY trips DESC
LIMIT 10;

\echo '9. Share of trips by pickup borough  (window over a total)'
SELECT z.borough,
       count(*)                                              AS trips,
       round(100.0 * count(*) / sum(count(*)) OVER (), 2)    AS pct_of_trips,
       round(avg(t.trip_distance)::numeric, 2)               AS avg_miles
FROM good_trips t
JOIN raw.zones z ON z.location_id = t.pu_location_id
GROUP BY z.borough
ORDER BY trips DESC;

\echo '10. Trip length and speed by hour  (median vs average)'
SELECT extract(hour FROM pickup_at)::int AS hour,
       round((percentile_cont(0.5) WITHIN GROUP (ORDER BY minutes))::numeric, 1) AS median_minutes,
       round(avg(minutes)::numeric, 1)                                           AS avg_minutes,
       round((sum(trip_distance) / (sum(minutes) / 60))::numeric, 1)             AS avg_mph
FROM (SELECT *, extract(epoch FROM dropoff_at - pickup_at) / 60 AS minutes FROM good_trips) t
WHERE minutes < 180
GROUP BY hour
ORDER BY hour;
