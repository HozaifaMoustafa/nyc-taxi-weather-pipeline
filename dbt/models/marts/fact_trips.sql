-- One row per taxi ride.
--
-- Incremental: a normal run rebuilds only the months that src/load.py loaded after we
-- last built them. delete+insert on source_month replaces the whole month, so a trip
-- that disappeared from the source also disappears here.
--
-- indexes is for Postgres and liquid_clustered_by for Databricks; each ignores the other.
-- dbt cannot see a ref inside an if, so it is named here too.
-- depends_on: {{ ref('stg_loaded_months') }}
{{ config(
    materialized='incremental',
    incremental_strategy='delete+insert',
    unique_key='source_month',
    indexes=[{'columns': ['source_month']}, {'columns': ['weather_hour_key']}],
    liquid_clustered_by=['pickup_date_key', 'pickup_zone_key']
) }}

select
    md5(concat_ws(
        '|', vendor_id, pickup_at, dropoff_at, pickup_zone_key, dropoff_zone_key,
        trip_distance, fare_amount, total_amount
    )) as trip_key,
    {{ date_key('pickup_at') }} as pickup_date_key,
    {{ utc_hour_key('pickup_hour_utc') }} as weather_hour_key,
    pickup_zone_key,
    dropoff_zone_key,
    payment_type_key,
    vendor_id,
    pickup_at,
    dropoff_at,
    passenger_count,
    trip_distance,
    round({{ seconds_between('pickup_at', 'dropoff_at') }} / 60.0, 2) as duration_minutes,
    fare_amount,
    tip_amount,
    tolls_amount,
    total_amount,
    source_month,
    current_timestamp as built_at
from {{ ref('stg_trips') }}

{% if is_incremental() %}
where source_month in (
    select m.source_month
    from {{ ref('stg_loaded_months') }} as m
    left join (
        select source_month, min(built_at) as built_at from {{ this }} group by source_month
    ) as built on built.source_month = m.source_month
    where built.built_at is null or m.loaded_at > built.built_at
)
{% endif %}
