select
    hour_utc,
    hour_utc at time zone 'America/New_York' as hour_local,
    temperature_c,
    precipitation_mm,
    snowfall_cm,
    wind_speed_kmh
from {{ source('clean', 'weather_hourly') }}
