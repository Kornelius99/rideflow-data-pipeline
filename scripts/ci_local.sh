#!/usr/bin/env bash
# Run the same steps as .github/workflows/ci.yml, against a brand-new, throwaway Postgres.
set -euo pipefail
docker run -d --rm --name rideflow-ci -e POSTGRES_USER=rideflow -e POSTGRES_PASSWORD=rideflow \
  -e POSTGRES_DB=rideflow -p 5433:5432 postgres:16-alpine > /dev/null
trap 'docker stop rideflow-ci > /dev/null' EXIT
until docker exec rideflow-ci pg_isready -U rideflow -q; do sleep 1; done
export DATABASE_URL=postgresql://rideflow:rideflow@localhost:5433/rideflow
echo "== lint";      ruff check .
echo "== generate";  python -m generator.generate --start 2026-11-01 --end 2026-11-10 | tail -1
echo "== pipeline";  python -m rideflow backfill --start 2026-11-01 --end 2026-11-10 | grep -E "^=== |\[quality"
echo "== tests";     pytest -q | tail -1
echo "CI PASSED"
