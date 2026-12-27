-- Two layers. raw = what the source sent. clean = right types, impossible rows removed.
-- Safe to rerun. src/load.py adds one partition per month to each trips table.

CREATE SCHEMA IF NOT EXISTS raw;
CREATE SCHEMA IF NOT EXISTS clean;

-- ---- raw --------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS raw.zones (
    location_id  integer PRIMARY KEY,
    borough      text,
    zone         text,
    service_zone text
);

-- No primary key: TLC gives trips no id.
-- Partitioned by month: reloading a month replaces its partition and touches nothing else.
CREATE TABLE IF NOT EXISTS raw.trips (
    source_month          date NOT NULL,     -- which file the row came from
    vendor_id             integer,
    pickup_at             timestamp,         -- NYC local time, no zone in the source
    dropoff_at            timestamp,
    passenger_count       bigint,
    trip_distance         double precision,  -- miles
    ratecode_id           bigint,
    store_and_fwd_flag    text,
    pu_location_id        integer,           -- joins to raw.zones.location_id
    do_location_id        integer,
    payment_type          bigint,
    fare_amount           double precision,
    extra                 double precision,
    mta_tax               double precision,
    tip_amount            double precision,  -- card tips only
    tolls_amount          double precision,
    improvement_surcharge double precision,
    total_amount          double precision,
    congestion_surcharge  double precision,
    airport_fee           double precision,
    cbd_congestion_fee    double precision,
    request_source        text
) PARTITION BY LIST (source_month);

CREATE INDEX IF NOT EXISTS trips_pickup_at_idx ON raw.trips (pickup_at);

-- The API response exactly as it arrived, one row per month.
CREATE TABLE IF NOT EXISTS raw.weather (
    source_month date PRIMARY KEY,
    response     jsonb NOT NULL,
    loaded_at    timestamptz NOT NULL DEFAULT now()
);

-- ---- clean ------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS clean.trips (
    source_month    date NOT NULL,
    vendor_id       smallint NOT NULL,
    pickup_at       timestamp NOT NULL,      -- NYC local time: use it for "hour of day"
    dropoff_at      timestamp NOT NULL,
    pickup_hour_utc timestamptz NOT NULL,    -- joins to clean.weather_hourly
    passenger_count smallint,                -- null for flex fare trips
    trip_distance   numeric(6, 2) NOT NULL,
    pu_location_id  smallint NOT NULL,
    do_location_id  smallint NOT NULL,
    payment_type    smallint NOT NULL,
    fare_amount     numeric(10, 2),          -- numeric: money must add up exactly. Null: broken fare
    tip_amount      numeric(10, 2) NOT NULL,
    tolls_amount    numeric(10, 2) NOT NULL,
    total_amount    numeric(10, 2) NOT NULL
) PARTITION BY LIST (source_month);

ALTER TABLE clean.trips ALTER fare_amount DROP NOT NULL;  -- for tables made before Week 16

CREATE INDEX IF NOT EXISTS clean_trips_pickup_hour_idx ON clean.trips (pickup_hour_utc);

CREATE TABLE IF NOT EXISTS clean.weather_hourly (
    hour_utc         timestamptz PRIMARY KEY,
    temperature_c    numeric(4, 1) NOT NULL,
    precipitation_mm numeric(5, 1) NOT NULL,
    rain_mm          numeric(5, 1) NOT NULL,
    snowfall_cm      numeric(5, 2) NOT NULL,
    wind_speed_kmh   numeric(5, 1) NOT NULL,
    weather_code     smallint NOT NULL
);
