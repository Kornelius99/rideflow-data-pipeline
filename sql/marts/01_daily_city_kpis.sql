create table if not exists marts.daily_city_kpis (
    trip_date date, city text, trips_requested int, trips_completed int,
    cancel_rate_pct numeric(5,1), revenue numeric(12,2), avg_fare numeric(8,2),
    avg_surge numeric(4,2), active_drivers int, primary key (trip_date, city));

delete from marts.daily_city_kpis
where trip_date between current_setting('rideflow.run_date')::date - 3 and current_setting('rideflow.run_date')::date;

insert into marts.daily_city_kpis
select trip_date, city,
       count(*)                                                        as trips_requested,
       count(*) filter (where status = 'completed')                    as trips_completed,
       round(100.0 * count(*) filter (where status <> 'completed') / count(*), 1) as cancel_rate_pct,
       coalesce(sum(fare), 0)                                          as revenue,
       round(avg(fare), 2)                                             as avg_fare,
       round(avg(surge_multiplier), 2)                                 as avg_surge,
       count(distinct driver_id) filter (where status = 'completed')   as active_drivers
from marts.fact_trips
where trip_date between current_setting('rideflow.run_date')::date - 3 and current_setting('rideflow.run_date')::date
group by trip_date, city;
