-- severity: error
select a.driver_id from marts.dim_driver a join marts.dim_driver b
  on a.driver_id = b.driver_id and a.driver_sk < b.driver_sk
 and a.valid_from < b.valid_to and b.valid_from < a.valid_to
