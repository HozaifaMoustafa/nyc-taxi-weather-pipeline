-- Week 5: raw tables. They mirror the source files; cleaning comes in Week 7.
-- Safe to rerun.

CREATE SCHEMA IF NOT EXISTS raw;

CREATE TABLE IF NOT EXISTS raw.zones (
    location_id  integer PRIMARY KEY,
    borough      text,
    zone         text,
    service_zone text
);

-- No primary key: TLC gives trips no id.
-- No foreign key to zones: raw accepts whatever the source sends.
CREATE TABLE IF NOT EXISTS raw.trips (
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
);

CREATE INDEX IF NOT EXISTS trips_pickup_at_idx ON raw.trips (pickup_at);
