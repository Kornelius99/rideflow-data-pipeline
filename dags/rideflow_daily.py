"""RideFlow daily pipeline. Each task calls the SAME functions the CLI uses.

The run that starts at 06:00 UTC on day D processes the data of day D-1 (yesterday),
because yesterday's files are complete by then.
"""
import os
from datetime import date, datetime, timedelta

from airflow.sdk import dag, task


def data_day(logical_date) -> date:
    return (logical_date - timedelta(days=1)).date()


def alert_on_failure(context):
    """Called by Airflow when a task fails for good (after all retries)."""
    ti = context["ti"]
    msg = (f"RideFlow FAILED: task '{ti.task_id}' for data day {data_day(context['logical_date'])}"
           f" after {ti.try_number} tries")
    print(msg)
    url = os.environ.get("SLACK_WEBHOOK_URL")  # set it in production; a secret, never in Git
    if url:
        import requests
        requests.post(url, json={"text": msg}, timeout=10)


@dag(
    schedule="0 6 * * *",                      # every day at 06:00 UTC
    start_date=datetime(2026, 11, 2),
    catchup=False,                             # backfills are run on purpose, not by accident
    max_active_runs=1,                         # SCD2 history must be built in date order
    default_args={
        "retries": 3,
        "retry_delay": timedelta(minutes=2),
        "retry_exponential_backoff": True,     # 2, 4, 8 minutes
        "on_failure_callback": alert_on_failure,
    },
    tags=["rideflow"],
)
def rideflow_daily():
    @task
    def load_trips(logical_date=None):
        from rideflow import ingest
        ingest.init()
        return ingest.load_trips(data_day(logical_date))

    @task
    def load_drivers(logical_date=None):
        from rideflow import ingest
        ingest.load_riders()
        return ingest.load_drivers(data_day(logical_date))

    @task
    def load_weather(logical_date=None):
        from rideflow import ingest
        return ingest.load_weather(data_day(logical_date))

    @task
    def build_staging(logical_date=None):
        from rideflow import transform
        return transform.build_staging(data_day(logical_date))

    @task
    def build_dims(logical_date=None):
        from rideflow import transform
        return transform.build_dims(data_day(logical_date))

    @task
    def build_facts(logical_date=None):
        from rideflow import transform
        return transform.build_facts(data_day(logical_date))

    @task
    def quality_gate(logical_date=None):
        from rideflow import quality
        return quality.run_checks(data_day(logical_date))  # raises -> task fails -> marts NOT published

    @task
    def publish_marts(logical_date=None):
        from rideflow import transform
        return transform.build_marts(data_day(logical_date))

    [load_trips(), load_drivers(), load_weather()] >> build_staging() >> build_dims() >> build_facts() \
        >> quality_gate() >> publish_marts()


rideflow_daily()
