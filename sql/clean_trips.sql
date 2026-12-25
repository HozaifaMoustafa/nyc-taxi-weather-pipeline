-- raw.trips -> clean.trips for one month. Run by src/load.py.
--
-- Some rides are in the source twice: once as flex fare (payment_type 0) and once as a
-- normal meter trip, equal in vendor, both times, both zones, distance and fare.
-- We keep the flex fare row, because it has the tip more often.
WITH good AS (
    SELECT *
    FROM raw.trips
    WHERE source_month = %(month)s
      AND pickup_at >= %(month)s
      AND pickup_at <  %(month)s + interval '1 month'
      AND dropoff_at > pickup_at
      AND trip_distance > 0
      AND trip_distance < 100
      AND fare_amount > 0
)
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
       fare_amount,
       tip_amount,
       tolls_amount,
       total_amount
FROM good
WHERE payment_type = 0
   OR NOT EXISTS (
       SELECT FROM good AS flex
       WHERE flex.payment_type = 0
         AND (flex.vendor_id, flex.pickup_at, flex.dropoff_at, flex.pu_location_id,
              flex.do_location_id, flex.trip_distance, flex.fare_amount)
           = (good.vendor_id, good.pickup_at, good.dropoff_at, good.pu_location_id,
              good.do_location_id, good.trip_distance, good.fare_amount)
   );
