create table if not exists marts.driver_daily_earnings (
    trip_date date, driver_id text, vehicle_type text, city text,
    trips int, revenue numeric(10,2), hours_on_trip numeric(6,2), primary key (trip_date, driver_id));

delete from marts.driver_daily_earnings
where trip_date between current_setting('rideflow.run_date')::date - 3 and current_setting('rideflow.run_date')::date;

insert into marts.driver_daily_earnings
select f.trip_date, f.driver_id, max(d.vehicle_type), max(d.city),
       count(*), sum(f.fare), round(sum(f.duration_min) / 60.0, 2)
from marts.fact_trips f
join marts.dim_driver d on d.driver_sk = f.driver_sk
where f.status = 'completed'
  and f.trip_date between current_setting('rideflow.run_date')::date - 3 and current_setting('rideflow.run_date')::date
group by f.trip_date, f.driver_id;
