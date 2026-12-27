{# The few things Postgres and Databricks write differently. Models use these macros, so
   there is one star schema for both. default__ is Postgres. #}

{# A number like 20260901 #}
{% macro date_key(day) %}{{ return(adapter.dispatch('date_key')(day)) }}{% endmacro %}
{% macro default__date_key(day) %}to_char({{ day }}, 'YYYYMMDD')::int{% endmacro %}
{% macro databricks__date_key(day) %}cast(date_format({{ day }}, 'yyyyMMdd') as int){% endmacro %}

{# A number like 2026090104. The Databricks session is in UTC, see profiles.yml. #}
{% macro utc_hour_key(moment) %}{{ return(adapter.dispatch('utc_hour_key')(moment)) }}{% endmacro %}
{% macro default__utc_hour_key(moment) %}to_char({{ moment }} at time zone 'UTC', 'YYYYMMDDHH24')::int{% endmacro %}
{% macro databricks__utc_hour_key(moment) %}cast(date_format({{ moment }}, 'yyyyMMddHH') as int){% endmacro %}

{# UTC moment -> New York clock #}
{% macro new_york_time(moment) %}{{ return(adapter.dispatch('new_york_time')(moment)) }}{% endmacro %}
{% macro default__new_york_time(moment) %}({{ moment }} at time zone 'America/New_York'){% endmacro %}
{% macro databricks__new_york_time(moment) %}cast(from_utc_timestamp({{ moment }}, 'America/New_York') as timestamp_ntz){% endmacro %}

{% macro seconds_between(first, last) %}{{ return(adapter.dispatch('seconds_between')(first, last)) }}{% endmacro %}
{% macro default__seconds_between(first, last) %}extract(epoch from {{ last }} - {{ first }}){% endmacro %}
{% macro databricks__seconds_between(first, last) %}timestampdiff(second, {{ first }}, {{ last }}){% endmacro %}

{% macro weekday_name(day) %}{{ return(adapter.dispatch('weekday_name')(day)) }}{% endmacro %}
{% macro default__weekday_name(day) %}to_char({{ day }}, 'FMDay'){% endmacro %}
{% macro databricks__weekday_name(day) %}date_format({{ day }}, 'EEEE'){% endmacro %}

{# 1 is Monday, 7 is Sunday #}
{% macro iso_weekday(day) %}{{ return(adapter.dispatch('iso_weekday')(day)) }}{% endmacro %}
{% macro default__iso_weekday(day) %}extract(isodow from {{ day }}){% endmacro %}
{% macro databricks__iso_weekday(day) %}extract(dayofweek_iso from {{ day }}){% endmacro %}

{# One row per day of the years between two dates, in a column full_date #}
{% macro days_of_years(first, last, relation) %}{{ return(adapter.dispatch('days_of_years')(first, last, relation)) }}{% endmacro %}
{% macro default__days_of_years(first, last, relation) %}
    select generate_series(
        date_trunc('year', {{ first }}),
        date_trunc('year', {{ last }}) + interval '1 year - 1 day',
        interval '1 day'
    )::date as full_date
    from {{ relation }}
{% endmacro %}
{% macro databricks__days_of_years(first, last, relation) %}
    select explode(sequence(first_day, last_day)) as full_date
    from (
        select
            cast(date_trunc('year', {{ first }}) as date) as first_day,
            date_sub(add_months(cast(date_trunc('year', {{ last }}) as date), 12), 1) as last_day
        from {{ relation }}
    )
{% endmacro %}

{% macro days_in_month(month) %}{{ return(adapter.dispatch('days_in_month')(month)) }}{% endmacro %}
{% macro default__days_in_month(month) %}extract(day from {{ month }} + interval '1 month - 1 day')::int{% endmacro %}
{% macro databricks__days_in_month(month) %}day(last_day({{ month }})){% endmacro %}

{# 743 in March and 721 in November, because the clocks change #}
{% macro new_york_hours_in_month(month) %}{{ return(adapter.dispatch('new_york_hours_in_month')(month)) }}{% endmacro %}
{% macro default__new_york_hours_in_month(month) %}
    (extract(epoch from ({{ month }} + interval '1 month') at time zone 'America/New_York'
        - {{ month }}::timestamp at time zone 'America/New_York') / 3600)::int
{% endmacro %}
{% macro databricks__new_york_hours_in_month(month) %}
    timestampdiff(hour, to_utc_timestamp({{ month }}, 'America/New_York'),
        to_utc_timestamp(add_months({{ month }}, 1), 'America/New_York'))
{% endmacro %}
