-- One row per loaded month: did everything arrive?
with raw_trips as (
    select source_month, count(*) as raw_trips
    from {{ source('raw', 'trips') }}
    group by source_month
),

clean_trips as (
    select source_month, count(*) as clean_trips, count(distinct pickup_at::date) as days_with_trips
    from {{ source('clean', 'trips') }}
    group by source_month
),

weather as (
    select date_trunc('month', hour_local)::date as source_month, count(*) as weather_hours
    from {{ ref('stg_weather_hourly') }}
    group by 1
)

select
    r.source_month,
    r.raw_trips,
    coalesce(c.clean_trips, 0) as clean_trips,
    round(100 - 100.0 * coalesce(c.clean_trips, 0) / r.raw_trips, 2) as rejected_pct,
    coalesce(c.days_with_trips, 0) as days_with_trips,
    extract(day from r.source_month + interval '1 month - 1 day')::int as days_in_month,
    coalesce(w.weather_hours, 0) as weather_hours,
    -- 743 in March and 721 in November, because the clocks change
    (extract(epoch from (r.source_month + interval '1 month') at time zone 'America/New_York'
        - r.source_month::timestamp at time zone 'America/New_York') / 3600)::int as hours_in_month
from raw_trips as r
left join clean_trips as c on c.source_month = r.source_month
left join weather as w on w.source_month = r.source_month
