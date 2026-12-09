"""The whole daily run, in order. Airflow calls these same functions, one task each."""
import time
from datetime import date, timedelta

from rideflow import ingest, quality, transform


def step(name, fn, *args):
    t0 = time.perf_counter()
    out = fn(*args)
    print(f"[{name:<14}] {out if out is not None else ''}  ({time.perf_counter() - t0:.1f}s)")
    return out


def run_day(day: date):
    print(f"=== RideFlow run for {day} ===")
    step("init", ingest.init)
    step("load riders", ingest.load_riders)
    step("load drivers", ingest.load_drivers, day)
    step("load trips", ingest.load_trips, day)
    step("load weather", ingest.load_weather, day)
    step("staging", transform.build_staging, day)
    step("dims", transform.build_dims, day)
    step("facts", transform.build_facts, day)
    step("quality", quality.run_checks, day)
    step("marts", transform.build_marts, day)


def backfill(start: date, end: date):
    d = start
    while d <= end:          # strictly in date order: SCD2 history depends on it
        run_day(d)
        d += timedelta(days=1)
