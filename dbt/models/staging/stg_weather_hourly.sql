select
    hour_utc,
    {{ new_york_time('hour_utc') }} as hour_local,
    temperature_c,
    precipitation_mm,
    snowfall_cm,
    wind_speed_kmh
from {{ source('clean', 'weather_hourly') }}
