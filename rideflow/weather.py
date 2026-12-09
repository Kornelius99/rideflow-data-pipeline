"""Hourly weather from the free Open-Meteo archive API (no key needed), with retries."""
import json
import time
from datetime import date, datetime
from pathlib import Path

import requests

URL = "https://archive-api.open-meteo.com/v1/archive"
CACHE = Path(__file__).resolve().parent.parent / ".cache" / "weather"  # absolute: workers run from any folder


def get_with_retry(params, attempts=4, backoff=2.0):
    for i in range(1, attempts + 1):
        try:
            r = requests.get(URL, params=params, timeout=20)
            if r.status_code == 429 or r.status_code >= 500:
                raise requests.HTTPError(f"HTTP {r.status_code}")
            r.raise_for_status()
            return r.json()
        except (requests.ConnectionError, requests.Timeout, requests.HTTPError) as e:
            if i == attempts:
                raise
            wait = backoff ** i
            print(f"  weather API attempt {i} failed ({e}); retrying in {wait:.0f}s")
            time.sleep(wait)


def fetch_hourly_rows(city, lat, lon, start: date, end: date):
    """Return [{'city', 'ts_utc', 'precip_mm', 'temp_c'}] for every hour, UTC."""
    CACHE.mkdir(parents=True, exist_ok=True)
    key = city.replace(" ", "_")
    f = CACHE / f"{key}_{start}_{end}.json"
    # Reuse any cached download that already covers this window (one API call per month, not per day)
    for g in sorted(CACHE.glob(f"{key}_*.json")):
        s, e = g.stem[len(key) + 1:].split("_")
        if s <= str(start) and str(end) <= e:
            f = g
            break
    if f.exists():
        js = json.loads(f.read_text())
    else:
        js = get_with_retry({"latitude": lat, "longitude": lon, "start_date": str(start), "end_date": str(end),
                             "hourly": "precipitation,temperature_2m", "timezone": "UTC"})
        f.write_text(json.dumps(js))
    h = js["hourly"]
    return [{"city": city, "ts_utc": t, "precip_mm": p or 0.0, "temp_c": tc}
            for t, p, tc in zip(h["time"], h["precipitation"], h["temperature_2m"], strict=True)
            if str(start) <= t[:10] <= str(end)]


def fetch_hourly(city, lat, lon, start, end):
    """{naive UTC datetime: precip_mm} - used by the generator."""
    return {datetime.fromisoformat(r["ts_utc"]): r["precip_mm"] for r in fetch_hourly_rows(city, lat, lon, start, end)}
