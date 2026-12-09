-- severity: error
-- Every completed trip must join to the driver version valid on that day (SCD2 lookup worked).
select trip_id from marts.fact_trips where status = 'completed' and driver_sk is null
