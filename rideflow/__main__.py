"""CLI:  python -m rideflow run --date 2026-11-05
         python -m rideflow backfill --start 2026-11-01 --end 2026-11-30
         python -m rideflow check --date 2026-11-05"""
import argparse
from datetime import date

from rideflow import pipeline, quality

ap = argparse.ArgumentParser(prog="rideflow")
sub = ap.add_subparsers(dest="cmd", required=True)
r = sub.add_parser("run")
r.add_argument("--date", type=date.fromisoformat, required=True)
b = sub.add_parser("backfill")
b.add_argument("--start", type=date.fromisoformat, required=True)
b.add_argument("--end", type=date.fromisoformat, required=True)
c = sub.add_parser("check")
c.add_argument("--date", type=date.fromisoformat, required=True)
a = ap.parse_args()

if a.cmd == "run":
    pipeline.run_day(a.date)
elif a.cmd == "backfill":
    pipeline.backfill(a.start, a.end)
else:
    quality.run_checks(a.date)
