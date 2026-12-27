{% test always_true(model, rule) %}
-- Fails for every row that breaks the rule. A rule that gives null counts as broken.
select *
from {{ model }}
where ({{ rule }}) is not true
{% endtest %}
