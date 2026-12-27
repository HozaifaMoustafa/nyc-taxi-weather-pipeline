-- One row per loaded month: when it was loaded and how many trips the source file had.
{% if target.type == 'databricks' %}

select source_month, loaded_at, raw_trips
from {{ source('raw', 'loaded_months') }}

{% else %}

select w.source_month, w.loaded_at, t.raw_trips
from {{ source('raw', 'weather') }} as w
inner join (
    select source_month, count(*) as raw_trips
    from {{ source('raw', 'trips') }}
    group by source_month
) as t on t.source_month = w.source_month

{% endif %}
