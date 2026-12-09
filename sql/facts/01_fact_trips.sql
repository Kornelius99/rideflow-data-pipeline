-- Incremental: only touch the last 3 days (the late-data window), never the whole table.
create table if not exists marts.fact_trips (
    trip_id text primary key, trip_date date not null, city text not null,
    rider_id text, driver_id text, driver_sk bigint,
    requested_at_utc timestamp not null, status text not null,
    distance_km numeric(8,2), duration_min numeric(8,1), fare numeric(10,2),
    surge_multiplier numeric(4,2), payment_method text, _updated_at timestamptz default now());

merge into marts.fact_trips f
using (
    select s.*, d.driver_sk
    from staging.stg_trips s
    left join marts.dim_driver d                       -- the driver VERSION valid on the trip date
           on d.driver_id = s.driver_id
          and s.trip_date >= d.valid_from and s.trip_date < d.valid_to
    where s.trip_date between current_setting('rideflow.run_date')::date - 3
                          and current_setting('rideflow.run_date')::date
) src
on f.trip_id = src.trip_id
when matched then update set
    status = src.status, fare = src.fare, driver_sk = src.driver_sk, _updated_at = now()
when not matched then insert
    (trip_id, trip_date, city, rider_id, driver_id, driver_sk, requested_at_utc, status,
     distance_km, duration_min, fare, surge_multiplier, payment_method)
values (src.trip_id, src.trip_date, src.city, src.rider_id, src.driver_id, src.driver_sk,
        src.requested_at_utc, src.status, src.distance_km, src.duration_min, src.fare,
        src.surge_multiplier, src.payment_method);
