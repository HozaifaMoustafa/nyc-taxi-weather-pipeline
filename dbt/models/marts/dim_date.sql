-- One row per day, for the years that us_holidays.csv covers.
-- To add a year, add its holidays to that file.
with days as (
    {{ days_of_years('min(holiday_date)', 'max(holiday_date)', ref('us_holidays')) }}
)

select
    {{ date_key('d.full_date') }} as date_key,
    d.full_date,
    cast(extract(year from d.full_date) as int) as year,
    cast(extract(month from d.full_date) as int) as month,
    {{ weekday_name('d.full_date') }} as weekday_name,
    {{ iso_weekday('d.full_date') }} in (6, 7) as is_weekend,
    h.holiday_date is not null as is_holiday
from days as d
left join {{ ref('us_holidays') }} as h on h.holiday_date = d.full_date
