select
    source_month,
    vendor_id,
    pickup_at,
    dropoff_at,
    pickup_hour_utc,
    pu_location_id as pickup_zone_key,
    do_location_id as dropoff_zone_key,
    payment_type as payment_type_key,
    passenger_count,
    trip_distance,
    fare_amount,
    tip_amount,
    tolls_amount,
    total_amount
from {{ source('clean', 'trips') }}
