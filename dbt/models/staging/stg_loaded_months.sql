select
    source_month,
    loaded_at
from {{ source('raw', 'weather') }}
