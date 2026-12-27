-- One row per pickup zone and hour. This table feeds the dashboard (Week 17).
-- Hours without a trip are kept as 0: leaving them out would make demand look too high.
with trips as (
    select
        f.pickup_zone_key,
        f.weather_hour_key,
        count(*) as trips,
        count(f.fare_amount) as trips_with_fare,
        sum(f.fare_amount) as fares,
        sum(f.fare_amount) filter (where f.payment_type_key = 1) as card_fares,
        sum(f.tip_amount) filter (where f.payment_type_key = 1) as card_tips
    from {{ ref('fact_trips') }} as f
    group by f.pickup_zone_key, f.weather_hour_key
)

select
    z.zone_key as pickup_zone_key,
    w.weather_hour_key,
    z.zone_name,
    z.borough,
    w.hour_local,
    w.hour_of_day,
    d.weekday_name,
    d.is_weekend,
    d.is_holiday,
    w.temperature_c,
    w.precipitation_mm,
    w.is_rainy,
    coalesce(t.trips, 0) as trips,
    coalesce(t.trips_with_fare, 0) as trips_with_fare,
    coalesce(t.fares, 0) as fares,
    coalesce(t.card_fares, 0) as card_fares,
    coalesce(t.card_tips, 0) as card_tips,
    round(t.fares / nullif(t.trips_with_fare, 0), 2) as avg_fare,
    round(100 * t.card_tips / t.card_fares, 1) as card_tip_pct
from {{ ref('dim_weather_hour') }} as w
cross join {{ ref('dim_zone') }} as z
inner join {{ ref('dim_date') }} as d on d.full_date = cast(w.hour_local as date)
left join trips as t
    on t.weather_hour_key = w.weather_hour_key
    and t.pickup_zone_key = z.zone_key
