{% test share_at_most(model, condition, max_pct) %}
-- A few odd rows are normal in real data, many are a problem. Fails if a month has too many.
select source_month, round(100.0 * count(*) filter (where {{ condition }}) / count(*), 3) as pct
from {{ model }}
group by source_month
having 100.0 * count(*) filter (where {{ condition }}) / count(*) > {{ max_pct }}
{% endtest %}
