create schema if not exists marts;
create table if not exists marts.dim_date as
select d::date                              as date_day,
       extract(isodow from d)::int          as iso_weekday,
       to_char(d, 'Dy')                     as weekday_name,
       extract(isodow from d) in (6, 7)     as is_weekend,
       date_trunc('month', d)::date         as month_start
from generate_series('2026-01-01'::date, '2027-12-31'::date, interval '1 day') d;
