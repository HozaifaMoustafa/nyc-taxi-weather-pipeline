-- raw.trips -> clean.trips for one month. Run by src/load.py.
-- sql/databricks_silver.sql has the same rules: change both together.
--
-- 1. Impossible trips and refunds are left out. Flex fare trips (payment_type 0) with a fare
--    of zero or less but a positive total are real rides with a broken fare, common in
--    November 2025: they stay, and the fare becomes unknown (null).
-- 2. One row per ride. The source has some rides twice, equal in vendor, both times, both
--    zones, distance and fare. We keep the flex fare row, then the one with the higher tip.
INSERT INTO clean.trips
SELECT source_month,
       vendor_id,
       pickup_at,
       dropoff_at,
       date_trunc('hour', pickup_at) AT TIME ZONE 'America/New_York',  -- NYC local -> UTC
       passenger_count,
       trip_distance,
       pu_location_id,
       do_location_id,
       payment_type,
       CASE WHEN fare_amount > 0 THEN fare_amount END,
       tip_amount,
       tolls_amount,
       total_amount
FROM (
    SELECT *,
           row_number() OVER (
               PARTITION BY vendor_id, pickup_at, dropoff_at, pu_location_id, do_location_id,
                            trip_distance, fare_amount
               ORDER BY CASE WHEN payment_type = 0 THEN 0 ELSE 1 END, tip_amount DESC, total_amount DESC
           ) AS copy
    FROM raw.trips
    WHERE source_month = %(month)s
      AND pickup_at >= %(month)s
      AND pickup_at <  %(month)s + interval '1 month'
      AND dropoff_at > pickup_at
      AND trip_distance > 0
      AND trip_distance < 100
      AND (fare_amount > 0 OR (payment_type = 0 AND total_amount > 0))
) AS good
WHERE copy = 1;
