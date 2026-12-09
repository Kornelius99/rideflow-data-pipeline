-- Reference data: the official city list + every messy spelling we've seen.
create schema if not exists ref;
create table if not exists ref.cities (city text primary key, tz text not null);
insert into ref.cities values
  ('New York', 'America/New_York'), ('Chicago', 'America/Chicago'), ('Austin', 'America/Chicago')
on conflict do nothing;

create table if not exists ref.city_alias (alias text primary key, city text references ref.cities);
insert into ref.city_alias values
  ('new york', 'New York'), ('nyc', 'New York'), ('new york city', 'New York'),
  ('chicago', 'Chicago'), ('chi', 'Chicago'), ('austin', 'Austin'),
  ('atx', 'Austin')   -- app release 2026-12-01 started sending "ATX"
on conflict do nothing;
