"""Profile the raw trip files BEFORE building anything: count every kind of mess."""
import collections
import json
import pathlib
import textwrap

rows = [json.loads(line) for f in sorted(pathlib.Path("landing/trips").glob("*/trips.jsonl"))
        for line in f.read_text().splitlines()]
ids = collections.Counter(r["trip_id"] for r in rows)
utc = sum(r["requested_at"].endswith("Z") for r in rows)
no_fare = sum(r["status"].lower() == "completed" and r["fare"] is None for r in rows)

print(f"events             {len(rows):>7,}")
print(f"duplicate events   {sum(n - 1 for n in ids.values()):>7,}")
for name in ("city", "status"):
    spellings = sorted({repr(r[name]) for r in rows})
    print(f"{name} spellings ({len(spellings)}):")
    print(textwrap.fill(", ".join(spellings), 72, initial_indent="    ", subsequent_indent="    "))
print(f"timestamps in UTC  {utc:>7,}   with a local offset {len(rows) - utc:,}")
print(f"completed, no fare {no_fare:>7,}")
