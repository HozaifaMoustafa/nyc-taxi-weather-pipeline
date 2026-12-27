-- Everything the project needs in Databricks. Safe to rerun: python src/setup_databricks.py
--
-- bronze: raw.files, the source files as they came
-- silver: right types, impossible rows and double rides removed (the same rules as Postgres)
-- gold:   the star schema, built by dbt from Week 15 on
CREATE CATALOG IF NOT EXISTS taxi_weather COMMENT 'NYC taxi trips and weather';
CREATE SCHEMA IF NOT EXISTS taxi_weather.raw COMMENT 'Bronze: exactly what the sources sent';
CREATE VOLUME IF NOT EXISTS taxi_weather.raw.files COMMENT 'Raw files, one folder per month';
CREATE SCHEMA IF NOT EXISTS taxi_weather.silver COMMENT 'Silver: checked types, one row per ride';

-- CLUSTER BY keeps rows of the same time together, so a query reads fewer files.
CREATE TABLE IF NOT EXISTS taxi_weather.silver.trips (
    source_month    DATE NOT NULL,
    vendor_id       SMALLINT NOT NULL,
    pickup_at       TIMESTAMP_NTZ NOT NULL COMMENT 'New York local time',
    dropoff_at      TIMESTAMP_NTZ NOT NULL COMMENT 'New York local time',
    pickup_hour_utc TIMESTAMP NOT NULL COMMENT 'Joins to weather_hourly',
    passenger_count SMALLINT COMMENT 'Missing for flex fare trips',
    trip_distance   DECIMAL(6, 2) NOT NULL,
    pu_location_id  SMALLINT NOT NULL,
    do_location_id  SMALLINT NOT NULL,
    payment_type    SMALLINT NOT NULL,
    fare_amount     DECIMAL(10, 2) COMMENT 'Missing when the source fare is broken',
    tip_amount      DECIMAL(10, 2) NOT NULL,
    tolls_amount    DECIMAL(10, 2) NOT NULL,
    total_amount    DECIMAL(10, 2) NOT NULL
) CLUSTER BY (pickup_at);

CREATE TABLE IF NOT EXISTS taxi_weather.silver.weather_hourly (
    source_month     DATE NOT NULL,
    hour_utc         TIMESTAMP NOT NULL,
    temperature_c    DECIMAL(4, 1) NOT NULL,
    precipitation_mm DECIMAL(5, 1) NOT NULL,
    rain_mm          DECIMAL(5, 1) NOT NULL,
    snowfall_cm      DECIMAL(5, 2) NOT NULL,
    wind_speed_kmh   DECIMAL(5, 1) NOT NULL,
    weather_code     SMALLINT NOT NULL
);

CREATE TABLE IF NOT EXISTS taxi_weather.silver.zones (
    location_id  SMALLINT NOT NULL,
    borough      STRING,
    zone         STRING,
    service_zone STRING
);

-- When each month was loaded. dbt uses it to find the months that changed.
CREATE TABLE IF NOT EXISTS taxi_weather.silver.loaded_months (
    source_month DATE NOT NULL,
    loaded_at    TIMESTAMP NOT NULL,
    raw_trips    BIGINT NOT NULL COMMENT 'Trips in the source file, bad rows included'
);

-- The Spark job writes its Parquet files here. dbt owns the tables of this schema.
CREATE SCHEMA IF NOT EXISTS taxi_weather.gold COMMENT 'Gold: star schema, dashboard table, results';
CREATE VOLUME IF NOT EXISTS taxi_weather.gold.files COMMENT 'Parquet files for other tools';
