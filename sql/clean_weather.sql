-- raw.weather -> clean.weather_hourly for one month. Run by src/load.py.
-- The JSON holds one list per variable; unnest turns the lists into rows.
-- The file covers whole UTC days, so it is cut to the hours of the New York month.
INSERT INTO clean.weather_hourly
SELECT h.time::timestamp AT TIME ZONE 'UTC',
       h.temperature_2m, h.precipitation, h.rain, h.snowfall, h.wind_speed_10m, h.weather_code
FROM raw.weather w
CROSS JOIN LATERAL jsonb_to_record(w.response -> 'hourly') AS j(
    "time" text[], temperature_2m numeric[], precipitation numeric[], rain numeric[],
    snowfall numeric[], wind_speed_10m numeric[], weather_code int[])
CROSS JOIN LATERAL unnest(j."time", j.temperature_2m, j.precipitation, j.rain,
                          j.snowfall, j.wind_speed_10m, j.weather_code)
    AS h("time", temperature_2m, precipitation, rain, snowfall, wind_speed_10m, weather_code)
WHERE w.source_month = %(month)s
  AND h.time::timestamp AT TIME ZONE 'UTC' >= %(month)s::timestamp AT TIME ZONE 'America/New_York'
  AND h.time::timestamp AT TIME ZONE 'UTC' <  (%(month)s + interval '1 month') AT TIME ZONE 'America/New_York'
ON CONFLICT (hour_utc) DO UPDATE
SET temperature_c    = EXCLUDED.temperature_c,
    precipitation_mm = EXCLUDED.precipitation_mm,
    rain_mm          = EXCLUDED.rain_mm,
    snowfall_cm      = EXCLUDED.snowfall_cm,
    wind_speed_kmh   = EXCLUDED.wind_speed_kmh,
    weather_code     = EXCLUDED.weather_code;
