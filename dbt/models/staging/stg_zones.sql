select
    location_id as zone_key,
    zone as zone_name,
    borough,
    service_zone
from {{ source('raw', 'zones') }}
