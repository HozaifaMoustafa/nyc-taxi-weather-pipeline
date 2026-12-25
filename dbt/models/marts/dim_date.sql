-- One row per day, for the years that us_holidays.csv covers.
-- To add a year, add its holidays to that file.
with days as (
    select generate_series(
        date_trunc('year', min(holiday_date)),
        date_trunc('year', max(holiday_date)) + interval '1 year - 1 day',
        interval '1 day'
    )::date as full_date
    from {{ ref('us_holidays') }}
)

select
    to_char(d.full_date, 'YYYYMMDD')::int as date_key,
    d.full_date,
    extract(year from d.full_date)::int as year,
    extract(month from d.full_date)::int as month,
    to_char(d.full_date, 'FMDay') as weekday_name,
    extract(isodow from d.full_date) in (6, 7) as is_weekend,
    h.holiday_date is not null as is_holiday
from days as d
left join {{ ref('us_holidays') }} as h on h.holiday_date = d.full_date
