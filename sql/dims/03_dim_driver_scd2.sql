-- SCD Type 2: keep history when a driver changes CITY or VEHICLE.
-- (rating is Type 1: just overwrite it, nobody reports on old ratings)
create table if not exists marts.dim_driver (
    driver_sk    bigserial primary key,      -- surrogate key: one per VERSION of a driver
    driver_id    text not null,              -- business key
    city         text, vehicle_type text, rating numeric(3,2),
    valid_from   date not null,
    valid_to     date not null default '9999-12-31',
    is_current   boolean not null default true);

-- 1) close the current version of drivers whose tracked columns changed
update marts.dim_driver d
set    valid_to = s._snapshot_date, is_current = false
from   raw.drivers_snapshot s
where  s._snapshot_date = current_setting('rideflow.run_date')::date
  and  d.driver_id = s.driver_id and d.is_current
  and  d.valid_from < s._snapshot_date        -- re-running an OLDER day must never rewrite newer history
  and  (d.city, d.vehicle_type) is distinct from (s.city, s.vehicle_type);

-- 2) open a new version for brand-new drivers and the ones we just closed
insert into marts.dim_driver (driver_id, city, vehicle_type, rating, valid_from)
select s.driver_id, s.city, s.vehicle_type, s.rating, s._snapshot_date
from   raw.drivers_snapshot s
left join marts.dim_driver d on d.driver_id = s.driver_id and d.is_current
where  s._snapshot_date = current_setting('rideflow.run_date')::date
  and  d.driver_id is null;

-- 3) Type 1 column: overwrite in place
update marts.dim_driver d set rating = s.rating
from   raw.drivers_snapshot s
where  s._snapshot_date = current_setting('rideflow.run_date')::date
  and  d.driver_id = s.driver_id and d.is_current and d.rating <> s.rating
  and  s._snapshot_date = (select max(_snapshot_date) from raw.drivers_snapshot);  -- only the newest value wins
