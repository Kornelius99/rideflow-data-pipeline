-- Raw JSON -> typed, deduplicated, cleaned trips. Bad rows go to quarantine, not to the bin.
create schema if not exists staging;
create schema if not exists quarantine;

drop table if exists staging.trips_typed;
create table staging.trips_typed as
with parsed as (
    select
        payload ->> 'trip_id'                          as trip_id,
        payload ->> 'rider_id'                         as rider_id,
        payload ->> 'driver_id'                        as driver_id,
        lower(trim(payload ->> 'city'))                as city_raw,
        (payload ->> 'requested_at')::timestamptz      as requested_at,   -- understands +offsets and Z
        lower(trim(payload ->> 'status'))              as status,
        (payload ->> 'distance_km')::numeric(8,2)      as distance_km,
        (payload ->> 'duration_min')::numeric(8,1)     as duration_min,
        (payload ->> 'fare')::numeric(10,2)            as fare,
        (payload ->> 'surge_multiplier')::numeric(4,2) as surge_multiplier,
        payload ->> 'payment_method'                   as payment_method,
        _batch_date, _loaded_at,
        row_number() over (partition by payload ->> 'trip_id'
                           order by _loaded_at desc) as rn        -- duplicates: keep the latest
    from raw.trips
)
select p.trip_id, p.rider_id, p.driver_id, p.city_raw, a.city,
       p.requested_at at time zone 'UTC'                as requested_at_utc,
       (p.requested_at at time zone c.tz)::date         as trip_date,      -- the city's LOCAL day
       p.status, p.distance_km, p.duration_min, p.fare, p.surge_multiplier, p.payment_method,
       p._batch_date, p._loaded_at
from parsed p
left join ref.city_alias a on a.alias = p.city_raw
left join ref.cities c on c.city = a.city
where p.rn = 1;

-- Rules a good row must pass. Anything else is quarantined WITH a reason.
drop table if exists quarantine.trips;
create table quarantine.trips as
select *, case
            when city is null                                   then 'unknown city: ' || city_raw
            when status not in ('completed', 'cancelled_by_rider', 'cancelled_by_driver')
                                                                then 'unknown status: ' || status
            when status = 'completed' and fare is null          then 'completed trip without fare'
          end as reason
from staging.trips_typed
where city is null
   or status not in ('completed', 'cancelled_by_rider', 'cancelled_by_driver')
   or (status = 'completed' and fare is null);

drop table if exists staging.stg_trips;
create table staging.stg_trips as
select t.* from staging.trips_typed t
where not exists (select 1 from quarantine.trips q where q.trip_id = t.trip_id);
