-- The mart must not lose or double trips. Returns a row only if the totals differ.
select fact.trips as in_fact, mart.trips as in_mart
from (select count(*) as trips from {{ ref('fact_trips') }}) as fact
cross join (select sum(trips) as trips from {{ ref('mart_hourly_demand_weather') }}) as mart
where fact.trips <> mart.trips
