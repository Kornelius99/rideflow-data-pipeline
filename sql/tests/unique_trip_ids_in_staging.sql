-- severity: error
-- After dedup, every trip_id must appear exactly once.
select trip_id, count(*) from staging.stg_trips group by trip_id having count(*) > 1
