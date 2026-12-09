"""Land raw data in Postgres. Every load is IDEMPOTENT: run it twice, get the same result.

Pattern: in ONE transaction, delete this batch's rows, insert the new ones, write an audit row.
If anything fails, the transaction rolls back and the table is untouched.
"""
import csv
import json
import os
from datetime import date, timedelta
from pathlib import Path

from psycopg.types.json import Jsonb

from rideflow.db import connect
from rideflow.weather import fetch_hourly_rows

# absolute path: Airflow workers do not start in the project folder
LANDING = Path(os.environ.get("RIDEFLOW_LANDING", Path(__file__).resolve().parent.parent / "landing"))
CITIES = {"New York": (40.71, -74.01), "Chicago": (41.88, -87.63), "Austin": (30.27, -97.74)}

DDL = """
create schema if not exists raw;
create table if not exists raw.trips (
    payload jsonb not null, _source_file text not null, _batch_date date not null,
    _loaded_at timestamptz not null default now());
create index if not exists trips_batch_idx on raw.trips (_batch_date);
create table if not exists raw.drivers_snapshot (
    driver_id text, name text, city text, vehicle_type text, rating numeric(3,2),
    _snapshot_date date not null, _loaded_at timestamptz not null default now());
create table if not exists raw.riders (
    rider_id text primary key, signup_date date, home_city text, _loaded_at timestamptz default now());
create table if not exists raw.weather_hourly (
    city text, ts_utc timestamp, precip_mm numeric(6,2), temp_c numeric(5,1),
    _loaded_at timestamptz default now(), primary key (city, ts_utc));
create table if not exists raw.load_audit (
    batch_date date, source text, rows_loaded int, loaded_at timestamptz default now());
"""


def init():
    with connect() as c:
        c.execute(DDL)


def _audit(c, day, source, n):
    c.execute("insert into raw.load_audit (batch_date, source, rows_loaded) values (%s, %s, %s)", (day, source, n))


def load_trips(day: date) -> int:
    f = LANDING / "trips" / f"date={day}" / "trips.jsonl"
    rows = [json.loads(line) for line in f.read_text().splitlines() if line.strip()]
    with connect() as c:  # one transaction
        c.execute("delete from raw.trips where _batch_date = %s", (day,))
        with c.cursor() as cur:
            cur.executemany("insert into raw.trips (payload, _source_file, _batch_date) values (%s, %s, %s)",
                            [(Jsonb(r), str(f), day) for r in rows])
        _audit(c, day, "trips", len(rows))
    return len(rows)


def load_drivers(day: date) -> int:
    f = LANDING / "drivers" / f"date={day}" / "drivers.csv"
    rows = list(csv.DictReader(open(f)))
    with connect() as c:
        c.execute("delete from raw.drivers_snapshot where _snapshot_date = %s", (day,))
        with c.cursor() as cur:
            cur.executemany("insert into raw.drivers_snapshot (driver_id, name, city, vehicle_type, rating, _snapshot_date)"
                            " values (%(driver_id)s, %(name)s, %(city)s, %(vehicle_type)s, %(rating)s, %(d)s)",
                            [dict(r, d=day) for r in rows])
        _audit(c, day, "drivers", len(rows))
    return len(rows)


def load_riders() -> int:
    rows = list(csv.DictReader(open(LANDING / "riders" / "riders.csv")))
    with connect() as c:
        with c.cursor() as cur:
            cur.executemany("insert into raw.riders (rider_id, signup_date, home_city) values"
                            " (%(rider_id)s, %(signup_date)s, %(home_city)s)"
                            " on conflict (rider_id) do update set home_city = excluded.home_city, _loaded_at = now()", rows)
    return len(rows)


def load_weather(day: date) -> int:
    """Upsert (insert or update) hourly weather. Natural key = (city, hour)."""
    n = 0
    with connect() as c:
        for city, (lat, lon) in CITIES.items():
            rows = fetch_hourly_rows(city, lat, lon, day - timedelta(days=1), day + timedelta(days=1))
            with c.cursor() as cur:
                cur.executemany("insert into raw.weather_hourly (city, ts_utc, precip_mm, temp_c)"
                                " values (%(city)s, %(ts_utc)s, %(precip_mm)s, %(temp_c)s)"
                                " on conflict (city, ts_utc) do update set precip_mm = excluded.precip_mm,"
                                " temp_c = excluded.temp_c, _loaded_at = now()", rows)
            n += len(rows)
        _audit(c, day, "weather", n)
    return n
