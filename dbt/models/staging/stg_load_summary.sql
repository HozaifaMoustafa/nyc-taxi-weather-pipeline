-- One row per loaded month: did everything arrive?
--
-- A table, not a view: on Postgres, rebuilding a view removes every view on top of it. This
-- model reads two other views, and rebuilding both at once ended in a deadlock.
{{ config(materialized='table') }}

with raw_trips as (
    select source_month, raw_trips
    from {{ ref('stg_loaded_months') }}
),

clean_trips as (
    select source_month, count(*) as clean_trips, count(distinct cast(pickup_at as date)) as days_with_trips
    from {{ source('clean', 'trips') }}
    group by source_month
),

weather as (
    select cast(date_trunc('month', hour_local) as date) as source_month, count(*) as weather_hours
    from {{ ref('stg_weather_hourly') }}
    group by 1
)

select
    r.source_month,
    r.raw_trips,
    coalesce(c.clean_trips, 0) as clean_trips,
    round(100 - 100.0 * coalesce(c.clean_trips, 0) / r.raw_trips, 2) as rejected_pct,
    coalesce(c.days_with_trips, 0) as days_with_trips,
    {{ days_in_month('r.source_month') }} as days_in_month,
    coalesce(w.weather_hours, 0) as weather_hours,
    {{ new_york_hours_in_month('r.source_month') }} as hours_in_month
from raw_trips as r
left join clean_trips as c on c.source_month = r.source_month
left join weather as w on w.source_month = r.source_month
