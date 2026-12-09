-- One row per city per hour: how many trips were requested, and how much did it rain?
create table if not exists marts.weather_demand (
    city text, hour_utc timestamp, trips_requested int, precip_mm numeric(6,2),
    temp_c numeric(5,1), avg_surge numeric(4,2), primary key (city, hour_utc));

delete from marts.weather_demand
where hour_utc >= current_setting('rideflow.run_date')::date - 3
  and hour_utc <  current_setting('rideflow.run_date')::date + 1;

insert into marts.weather_demand
select f.city, date_trunc('hour', f.requested_at_utc) as hour_utc, count(*),
       max(w.precip_mm), max(w.temp_c), round(avg(f.surge_multiplier), 2)
from marts.fact_trips f
left join raw.weather_hourly w
       on w.city = f.city and w.ts_utc = date_trunc('hour', f.requested_at_utc)
where f.requested_at_utc >= current_setting('rideflow.run_date')::date - 3
  and f.requested_at_utc <  current_setting('rideflow.run_date')::date + 1
group by 1, 2;
