"""Run the SQL layers in order. Each SQL file runs inside the same transaction as its layer."""
from datetime import date
from pathlib import Path

from rideflow.db import connect

SQL = Path(__file__).resolve().parent.parent / "sql"


def run_layer(layer: str, day: date) -> str:
    files = sorted((SQL / layer).glob("*.sql"))
    with connect() as c:  # all files of a layer commit together, or not at all
        c.execute("select set_config('rideflow.run_date', %s, true)", (str(day),))
        for f in files:
            c.execute(f.read_text())
    return ", ".join(f.stem for f in files)


def build_staging(day): return run_layer("staging", day)
def build_dims(day):    return run_layer("dims", day)
def build_facts(day):   return run_layer("facts", day)
def build_marts(day):   return run_layer("marts", day)
