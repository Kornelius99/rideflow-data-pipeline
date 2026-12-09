-- severity: error
select driver_id from marts.dim_driver group by driver_id
having count(*) filter (where is_current) <> 1
