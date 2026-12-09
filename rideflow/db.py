import os
from contextlib import contextmanager

import psycopg

DSN = os.environ.get("DATABASE_URL", "postgresql://rideflow:rideflow@localhost:5432/rideflow")


@contextmanager
def connect():
    """One transaction per block: commit on success, roll back on any error."""
    with psycopg.connect(DSN) as conn:
        yield conn


def run_sql_file(conn, path, params=None):
    sql = open(path).read()
    conn.execute(sql, params or {})


def scalar(conn, sql, params=None):
    return conn.execute(sql, params or {}).fetchone()[0]
