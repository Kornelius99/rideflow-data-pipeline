"""Data quality gate. Runs after the fact table, BEFORE the marts are published.

- every file in sql/tests returns the rows that BREAK a rule (0 rows = pass)
- freshness: the fact table must have trips for the run date
- volume: today's trips must be within 50% of the trailing 7-day average
- quarantine rate: more than 2% of the day's rows quarantined is an error
Any error raises DataQualityError, which fails the pipeline run.
"""
from datetime import date, timedelta
from pathlib import Path

from rideflow.db import connect, scalar

TESTS = Path(__file__).resolve().parent.parent / "sql" / "tests"


class DataQualityError(Exception):
    pass


def run_checks(day: date, verbose=True) -> list[tuple[str, str, int]]:
    results = []  # (check, severity, failing_rows)
    with connect() as c:
        for f in sorted(TESTS.glob("*.sql")):
            sql = f.read_text()
            sev = "warn" if "severity: warn" in sql else "error"
            n = scalar(c, f"select count(*) from ({sql}) t")
            results.append((f.stem, sev, n))

        n_today = scalar(c, "select count(*) from marts.fact_trips where trip_date = %s", (day,))
        results.append(("freshness: trips exist for run date", "error", 0 if n_today > 0 else 1))

        avg7 = scalar(c, "select avg(n) from (select trip_date, count(*) n from marts.fact_trips"
                         " where trip_date between %s and %s group by 1) x", (day - timedelta(7), day - timedelta(1)))
        off = avg7 is not None and abs(n_today - float(avg7)) > 0.5 * float(avg7)
        results.append((f"volume: {n_today} trips vs 7-day avg {round(avg7) if avg7 else '-'}", "warn", int(off)))

        bad = scalar(c, "select count(*) from quarantine.trips where _batch_date = %s", (day,))  # rows from TODAY's file
        total = scalar(c, "select count(*) from staging.trips_typed where _batch_date = %s", (day,))
        pct = 100.0 * bad / total if total else 0
        results.append((f"quarantine rate: {bad}/{total} rows = {pct:.2f}%", "error", int(pct > 2)))

    if verbose:
        for name, sev, n in results:
            status = "PASS" if n == 0 else ("FAIL" if sev == "error" else "WARN")
            print(f"  {status:4}  {name}" + (f"  ({n} rows)" if n and "rate" not in name and "volume" not in name else ""))
    errors = [r for r in results if r[1] == "error" and r[2] > 0]
    if errors:
        raise DataQualityError(f"{len(errors)} check(s) failed: " + ", ".join(e[0] for e in errors))
    return f"{len(results)} checks, {len(errors)} errors, {sum(1 for r in results if r[1]=='warn' and r[2])} warnings"
