-- severity: warn
-- referential integrity: trips should point at a known rider
select f.trip_id from marts.fact_trips f left join marts.dim_rider r using (rider_id)
where r.rider_id is null
