select
    {{ utc_hour_key('hour_utc') }} as weather_hour_key,
    hour_utc,
    hour_local,
    cast(extract(hour from hour_local) as int) as hour_of_day,
    temperature_c,
    precipitation_mm,
    snowfall_cm,
    wind_speed_kmh,
    precipitation_mm >= 0.5 as is_rainy
from {{ ref('stg_weather_hourly') }}
