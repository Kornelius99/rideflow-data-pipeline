"""Integration tests: need the Postgres from docker-compose and the landing files."""
from datetime import date

from rideflow import ingest
from rideflow.db import connect, scalar

DAY = date(2026, 11, 5)


def test_trip_load_is_idempotent():
    ingest.init()
    first = ingest.load_trips(DAY)
    ingest.load_trips(DAY)                      # run it again...
    with connect() as c:                        # ...and nothing is doubled
        assert scalar(c, "select count(*) from raw.trips where _batch_date = %s", (DAY,)) == first


def test_messy_city_names_are_mapped():
    with connect() as c:
        assert scalar(c, "select count(*) from staging.stg_trips where city is null") == 0
        assert scalar(c, "select count(distinct city) from staging.stg_trips") == 3


def test_no_duplicate_trips_reach_the_fact_table():
    with connect() as c:
        dupes = scalar(c, "select count(*) - count(distinct trip_id) from marts.fact_trips")
        assert dupes == 0


def test_rerunning_an_older_day_keeps_driver_history():
    """A backfill re-runs old days after newer ones; SCD2 history must not change."""
    from rideflow.transform import run_layer

    q = "select md5(string_agg(concat_ws('|', driver_sk, valid_from, valid_to, is_current), ',' order by driver_sk))" \
        " from marts.dim_driver"
    with connect() as c:
        before = scalar(c, q)
    run_layer("dims", DAY)
    with connect() as c:
        assert scalar(c, q) == before
