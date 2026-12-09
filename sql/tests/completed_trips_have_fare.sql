-- severity: error
select trip_id from marts.fact_trips where status = 'completed' and fare is null
