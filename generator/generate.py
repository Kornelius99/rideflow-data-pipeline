"""Generate RideFlow's daily landing files: realistic AND deliberately messy.

Riders react to the REAL hourly rain in each city (fetched from Open-Meteo once
and cached), so the pipeline has a genuine signal to find later.

Mess we inject on purpose (the pipeline must handle all of it):
  - ~2% duplicate trip events (the app retries a send)
  - ~3% late events (a trip lands in the NEXT day's file)
  - mixed timestamp formats: local time with offset, or UTC with 'Z'
  - dirty city names ('NYC', ' new york ') and status casing ('Completed')
  - ~0.5% completed trips with a missing fare

usage: python -m generator.generate --start 2026-11-01 --end 2026-11-30
"""
import argparse
import csv
import json
import os
import random
import uuid
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from rideflow.weather import fetch_hourly

LANDING = Path(os.environ.get("RIDEFLOW_LANDING", Path(__file__).resolve().parent.parent / "landing"))
CITIES = {  # name: (tz, lat, lon, base trips per hour, base fare per km)
    "New York": ("America/New_York", 40.71, -74.01, 30, 2.10),
    "Chicago": ("America/Chicago", 41.88, -87.63, 18, 1.80),
    "Austin": ("America/Chicago", 30.27, -97.74, 12, 1.60),
}
DIRTY_CITY = {"New York": ["NYC", " new york ", "New York City"], "Chicago": ["chicago", "CHI"], "Austin": ["austin "]}
HOURLY = [.3, .2, .15, .1, .1, .2, .5, .9, 1.2, .9, .7, .7, .8, .7, .7, .8, 1.0, 1.3, 1.2, 1.0, .9, .8, .7, .5]
VEHICLES = ["economy", "comfort", "xl"]


def build_drivers(rng, n=240):
    cities = list(CITIES)
    return [{"driver_id": f"D{i:04d}", "name": f"Driver {i}", "city": rng.choice(cities),
             "vehicle_type": rng.choices(VEHICLES, [70, 22, 8])[0], "rating": round(rng.uniform(4.3, 5.0), 2)}
            for i in range(1, n + 1)]


def evolve_drivers(rng, drivers):
    """Each day a few drivers upgrade their car or move city -> SCD Type 2 material."""
    for d in drivers:
        r = rng.random()
        if r < 0.004:
            d["vehicle_type"] = rng.choice([v for v in VEHICLES if v != d["vehicle_type"]])
        elif r < 0.006:
            d["city"] = rng.choice([c for c in CITIES if c != d["city"]])
        d["rating"] = round(min(5.0, max(4.0, d["rating"] + rng.uniform(-0.02, 0.02))), 2)


def write_csv(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def make_trip(rng, city, local_dt, rain_mm, drivers_by_city, n_riders):
    tz = ZoneInfo(CITIES[city][0])
    surge = 1.0 + (0.5 if rain_mm >= 1 else 0.25 if rain_mm > 0.2 else 0) + (0.25 if local_dt.hour in (8, 17, 18) else 0)
    r = rng.random()
    status = "completed" if r < 0.86 else "cancelled_by_rider" if r < 0.95 else "cancelled_by_driver"
    dist = round(rng.lognormvariate(1.5, 0.6), 2)
    fare = round((2.5 + dist * CITIES[city][4]) * surge, 2) if status == "completed" else None
    if status == "completed" and rng.random() < 0.005:
        fare = None  # data bug upstream
    req = local_dt.replace(tzinfo=tz)
    ts = req.isoformat() if rng.random() < 0.7 else req.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {
        "trip_id": str(uuid.UUID(int=rng.getrandbits(128))),
        "rider_id": f"R{rng.randint(1, n_riders):05d}",
        "driver_id": (rng.choice(drivers_by_city[city])["driver_id"]
                      if status != "cancelled_by_rider" or rng.random() < .5 else None),
        "city": rng.choice(DIRTY_CITY[city]) if rng.random() < 0.08 else city,
        "requested_at": ts,
        "status": status.title() if rng.random() < 0.05 else status,
        "distance_km": dist if status == "completed" else None,
        "duration_min": round(dist * rng.uniform(2.2, 4.0), 1) if status == "completed" else None,
        "fare": fare,
        "surge_multiplier": surge,
        "payment_method": rng.choice(["card", "card", "card", "wallet", "cash"]),
    }


def generate(start: date, end: date, seed=42, n_riders=6000):
    rng = random.Random(seed)
    drivers = build_drivers(rng)
    write_csv(LANDING / "riders" / "riders.csv",
              [{"rider_id": f"R{i:05d}", "signup_date": (start - timedelta(days=rng.randint(1, 900))).isoformat(),
                "home_city": rng.choice(list(CITIES))} for i in range(1, n_riders + 1)])
    # one download per city, with a day either side so the daily loads never need the API again
    rain = {c: fetch_hourly(c, CITIES[c][1], CITIES[c][2], start - timedelta(days=1), end + timedelta(days=1)) for c in CITIES}
    late = []  # trips that will arrive in the next file
    d = start
    while d <= end:
        evolve_drivers(rng, drivers)
        write_csv(LANDING / "drivers" / f"date={d}" / "drivers.csv", drivers)
        by_city = {c: [x for x in drivers if x["city"] == c] for c in CITIES}
        todays, late, still_late = late, [], []
        for city, (tzname, _, _, base, _) in CITIES.items():
            tz = ZoneInfo(tzname)
            for hour in range(24):
                local = datetime(d.year, d.month, d.day, hour)
                utc_hour = local.replace(tzinfo=tz).astimezone(timezone.utc).replace(minute=0, tzinfo=None)
                mm = rain[city].get(utc_hour, 0.0)
                weekend = 1.15 if d.weekday() >= 5 and hour >= 20 else 1.0
                lam = base * HOURLY[hour] * weekend * (1 + min(mm, 4) * 0.35)
                for _ in range(max(0, int(rng.gauss(lam, lam ** 0.5)))):
                    t = make_trip(rng, city, local + timedelta(minutes=rng.randint(0, 59), seconds=rng.randint(0, 59)),
                                  mm, by_city, n_riders)
                    (still_late if rng.random() < 0.03 else todays).append(t)
                    if rng.random() < 0.02:
                        todays.append(dict(t))  # duplicate send
        late = still_late
        rng.shuffle(todays)
        out = LANDING / "trips" / f"date={d}" / "trips.jsonl"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text("".join(json.dumps(t) + "\n" for t in todays))
        print(f"{d}  trips file: {len(todays):5d} events  (late carried to next day: {len(late)})")
        d += timedelta(days=1)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", type=date.fromisoformat, required=True)
    ap.add_argument("--end", type=date.fromisoformat, required=True)
    a = ap.parse_args()
    generate(a.start, a.end)
