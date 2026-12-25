select
    to_char(hour_utc at time zone 'UTC', 'YYYYMMDDHH24')::int as weather_hour_key,
    hour_utc,
    hour_local,
    extract(hour from hour_local)::int as hour_of_day,
    temperature_c,
    precipitation_mm,
    snowfall_cm,
    wind_speed_kmh,
    precipitation_mm >= 0.5 as is_rainy
from {{ ref('stg_weather_hourly') }}
