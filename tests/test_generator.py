"""Unit tests: fast, no database."""
import random
from datetime import datetime

from generator.generate import CITIES, build_drivers, make_trip


def test_drivers_are_deterministic():
    assert build_drivers(random.Random(1)) == build_drivers(random.Random(1))


def test_cancelled_trips_have_no_fare():
    rng = random.Random(7)
    drivers = build_drivers(rng)
    by_city = {c: [d for d in drivers if d["city"] == c] for c in CITIES}
    trips = [make_trip(rng, "Chicago", datetime(2026, 11, 3, 8), 0.0, by_city, 100) for _ in range(500)]
    assert all(t["fare"] is None for t in trips if t["status"].lower().startswith("cancel"))


def test_rain_raises_surge():
    rng = random.Random(3)
    drivers = build_drivers(rng)
    by_city = {c: [d for d in drivers if d["city"] == c] for c in CITIES}
    dry = make_trip(rng, "Austin", datetime(2026, 11, 3, 13), 0.0, by_city, 100)
    wet = make_trip(rng, "Austin", datetime(2026, 11, 3, 13), 3.0, by_city, 100)
    assert wet["surge_multiplier"] > dry["surge_multiplier"]
