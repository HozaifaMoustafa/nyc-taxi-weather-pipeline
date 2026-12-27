-- Bronze files -> silver tables for one month. Run by src/build_silver.py.
-- REPLACE WHERE swaps the month in one step: a rerun gives the same result, and nobody
-- ever sees half a month. The cleaning rules are those of sql/clean_trips.sql.

INSERT INTO taxi_weather.silver.trips
REPLACE WHERE source_month = :month
WITH good AS (
    SELECT *, to_utc_timestamp(date_trunc('HOUR', tpep_pickup_datetime), 'America/New_York') AS first_utc
    FROM parquet.`/Volumes/taxi_weather/raw/files/yellow`
    WHERE year = year(:month)
      AND month = month(:month)
      AND tpep_pickup_datetime >= :month
      AND tpep_pickup_datetime <  add_months(:month, 1)
      AND tpep_dropoff_datetime > tpep_pickup_datetime
      AND trip_distance > 0
      AND trip_distance < 100
      AND fare_amount > 0
)
SELECT :month,
       VendorID,
       tpep_pickup_datetime,
       tpep_dropoff_datetime,
       -- In November 1 am happens twice. Databricks takes the first one, Postgres the second.
       -- Take the second here too, so both give the same answer.
       CASE WHEN from_utc_timestamp(first_utc + INTERVAL 1 HOUR, 'America/New_York')
                 = from_utc_timestamp(first_utc, 'America/New_York')
            THEN first_utc + INTERVAL 1 HOUR
            ELSE first_utc
       END,
       passenger_count,
       trip_distance,
       PULocationID,
       DOLocationID,
       payment_type,
       fare_amount,
       tip_amount,
       tolls_amount,
       total_amount
FROM good
WHERE payment_type = 0
   OR NOT EXISTS (
       SELECT 1 FROM good AS flex
       WHERE flex.payment_type = 0
         AND flex.VendorID = good.VendorID
         AND flex.tpep_pickup_datetime = good.tpep_pickup_datetime
         AND flex.tpep_dropoff_datetime = good.tpep_dropoff_datetime
         AND flex.PULocationID = good.PULocationID
         AND flex.DOLocationID = good.DOLocationID
         AND flex.trip_distance = good.trip_distance
         AND flex.fare_amount = good.fare_amount
   );

INSERT INTO taxi_weather.silver.weather_hourly
REPLACE WHERE source_month = :month
WITH response AS (
    SELECT from_json(value, 'hourly STRUCT<time ARRAY<STRING>, temperature_2m ARRAY<DOUBLE>,
        precipitation ARRAY<DOUBLE>, rain ARRAY<DOUBLE>, snowfall ARRAY<DOUBLE>,
        wind_speed_10m ARRAY<DOUBLE>, weather_code ARRAY<INT>>').hourly AS hourly
    FROM text.`/Volumes/taxi_weather/raw/files/weather`
    WHERE year = year(:month) AND month = month(:month)
),
hours AS (
    SELECT to_timestamp(concat(h.time, ':00Z')) AS hour_utc, h.*
    FROM response
    LATERAL VIEW explode(arrays_zip(hourly.time, hourly.temperature_2m, hourly.precipitation, hourly.rain,
        hourly.snowfall, hourly.wind_speed_10m, hourly.weather_code)) AS h
)
SELECT :month, hour_utc, temperature_2m, precipitation, rain, snowfall, wind_speed_10m, weather_code
FROM hours
WHERE hour_utc >= to_utc_timestamp(:month, 'America/New_York')
  AND hour_utc <  to_utc_timestamp(add_months(:month, 1), 'America/New_York');

INSERT OVERWRITE taxi_weather.silver.zones
SELECT LocationID, Borough, Zone, service_zone
FROM read_files('/Volumes/taxi_weather/raw/files/zones', format => 'csv', header => true,
    schema => 'LocationID SMALLINT, Borough STRING, Zone STRING, service_zone STRING');

-- Last, so that dbt sees the month only when everything above is in place.
INSERT INTO taxi_weather.silver.loaded_months
REPLACE WHERE source_month = :month
SELECT :month, current_timestamp(), count(*)
FROM parquet.`/Volumes/taxi_weather/raw/files/yellow`
WHERE year = year(:month) AND month = month(:month);
