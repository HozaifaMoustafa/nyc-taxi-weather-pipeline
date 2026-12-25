-- raw.trips -> clean.trips for one month. Run by src/load.py.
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
FROM raw.trips
WHERE source_month = %(month)s
  AND pickup_at >= %(month)s
  AND pickup_at <  %(month)s + interval '1 month'
  AND dropoff_at > pickup_at
  AND trip_distance > 0
  AND trip_distance < 100
  AND fare_amount > 0;
