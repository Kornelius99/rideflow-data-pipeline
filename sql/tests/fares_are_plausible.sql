-- severity: error
-- accepted range: a fare is positive and under $500
select trip_id, fare from marts.fact_trips where fare <= 0 or fare > 500
