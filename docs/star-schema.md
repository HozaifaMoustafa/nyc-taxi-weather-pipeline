# Star schema

![Star schema](star-schema.png)

Source: [`star-schema.dbml`](star-schema.dbml) (paste it into dbdiagram.io). Redraw with `python docs/draw_star_schema.py`. dbt builds the tables: see [`dbt/models/marts`](../dbt/models/marts).

**Grain:** one row in `fact_trips` is one taxi ride.

| Decision | Why |
|---|---|
| `trip_key` is a hash of vendor, both times, both zones, distance, fare and total | TLC gives no id. In August and September these columns identify every clean trip |
| Rides recorded twice are removed before the fact table | Otherwise "one row per ride" is false; see Week 9 in `progress.md` |
| Weather joins on the UTC hour | In November 1 am happens twice; local time would match two weather rows |
| Hour of day lives in `dim_weather_hour` | It already has one row per hour, so a separate time dimension adds nothing |
| `dim_zone` is used twice, for pickup and dropoff | One table, two roles |
| Official TLC codes are the keys of `dim_zone` and `dim_payment_type` | They are small and stable; a new number would only add a lookup |
| `has_recorded_tips` in `dim_payment_type` | Cash tips are not recorded, so tip averages must leave cash out |
| Zones are SCD type 1 (overwrite) | We only want the current name. Type 2 (keep history) pays off when an old value changes the meaning of old facts |
| `vendor_id` stays in the fact table | A dimension with one column is not worth a join |
| No tips percentage in the fact table | Ratios do not add up. Store tip and fare, divide after summing |

**Mart:** `mart_hourly_demand_weather`, one row per pickup zone and hour, including hours with 0 trips.
