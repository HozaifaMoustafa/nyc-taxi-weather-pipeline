{% test between(model, column_name, min_value, max_value) %}
-- Fails for every row outside the range. An empty value is not checked here.
select {{ column_name }}
from {{ model }}
where {{ column_name }} < {{ min_value }} or {{ column_name }} > {{ max_value }}
{% endtest %}
