create table if not exists marts.dim_rider (
    rider_id text primary key, signup_date date, home_city text);
insert into marts.dim_rider
select rider_id, signup_date, home_city from raw.riders
on conflict (rider_id) do update set home_city = excluded.home_city;
