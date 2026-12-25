-- First answer to the project question: does rain change taxi trips?
-- Uses every month loaded into clean.
-- Rainy hours are compared with dry hours of the SAME month, weekday and hour. A plain
-- average would mix the effect of rain with the effect of, say, 4 am.

WITH hourly AS (
    SELECT w.hour_utc,
           extract(month  FROM w.hour_utc AT TIME ZONE 'America/New_York') AS month,
           extract(isodow FROM w.hour_utc AT TIME ZONE 'America/New_York') AS weekday,
           extract(hour   FROM w.hour_utc AT TIME ZONE 'America/New_York') AS hour,
           w.precipitation_mm >= 0.5                                       AS rainy,
           count(t.pickup_at)                                              AS trips,
           avg(t.fare_amount)                                              AS avg_fare,
           sum(t.tip_amount)  FILTER (WHERE t.payment_type = 1)            AS card_tips,
           sum(t.fare_amount) FILTER (WHERE t.payment_type = 1)            AS card_fares
    FROM clean.weather_hourly w
    LEFT JOIN clean.trips t ON t.pickup_hour_utc = w.hour_utc   -- LEFT: keep hours without trips
    GROUP BY w.hour_utc
),
slots AS (
    SELECT month, weekday, hour,
           count(*)      FILTER (WHERE rainy)              AS rainy_hours,
           avg(trips)    FILTER (WHERE rainy)              AS rain_trips,
           avg(trips)    FILTER (WHERE NOT rainy)          AS dry_trips,
           avg(avg_fare) FILTER (WHERE rainy)              AS rain_fare,
           avg(avg_fare) FILTER (WHERE NOT rainy)          AS dry_fare,
           sum(card_tips) FILTER (WHERE rainy)     / sum(card_fares) FILTER (WHERE rainy)     AS rain_tip,
           sum(card_tips) FILTER (WHERE NOT rainy) / sum(card_fares) FILTER (WHERE NOT rainy) AS dry_tip
    FROM hourly
    GROUP BY month, weekday, hour
)
SELECT sum(rainy_hours)                                                             AS rainy_hours,
       round(sum(rain_trips * rainy_hours) / sum(rainy_hours))                      AS trips_per_hour_rain,
       round(sum(dry_trips  * rainy_hours) / sum(rainy_hours))                      AS trips_per_hour_dry,
       round(100 * (sum(rain_trips * rainy_hours) / sum(dry_trips * rainy_hours) - 1), 1) AS trips_change_pct,
       round(sum(rain_fare * rainy_hours) / sum(rainy_hours), 2)                    AS fare_rain,
       round(sum(dry_fare  * rainy_hours) / sum(rainy_hours), 2)                    AS fare_dry,
       round(100 * sum(rain_tip * rainy_hours) / sum(rainy_hours), 1)               AS card_tip_pct_rain,
       round(100 * sum(dry_tip  * rainy_hours) / sum(rainy_hours), 1)               AS card_tip_pct_dry
FROM slots
WHERE rainy_hours > 0 AND dry_trips IS NOT NULL;
