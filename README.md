# RideFlow: an end-to-end data pipeline

A production-style batch pipeline for a (simulated) ride-hailing company, built step by step in the
**Lakehouse_Lab** YouTube series *Data Engineering Project 1*.

![architecture](docs/architecture.png)

## What it answers
1. Trips, revenue and cancel rate per city per day
2. Driver earnings and hours on trips
3. When and where surge pricing kicks in
4. Does rain change demand? (joined with **real** hourly weather from Open-Meteo)

## What it shows
| Skill | Where |
|---|---|
| Idempotent ingestion (delete+insert per batch, upserts), audit table, API retries with backoff | `rideflow/ingest.py`, `rideflow/weather.py` |
| Cleaning in SQL: dedup with `ROW_NUMBER`, UTC vs local business day, alias mapping, quarantine with reasons | `sql/staging/` |
| Star schema, **SCD Type 2** drivers, incremental `MERGE` with a 3-day late-data window | `sql/dims/`, `sql/facts/` |
| Data quality gate: SQL tests + freshness, volume and quarantine-rate checks; marts publish only if it passes | `sql/tests/`, `rideflow/quality.py` |
| Orchestration: Airflow DAG with retries, failure alerts, ordered backfills | `dags/rideflow_daily.py` |
| CI: lint + full pipeline run + pytest on a fresh Postgres for every PR | `.github/workflows/ci.yml` |

The source data is generated on purpose with real-world mess: ~2% duplicate events, ~3% late events,
mixed time-zone formats, inconsistent city/status spellings and missing fares.

## Run it (about 5 minutes)
Needs Docker and Python 3.11+.
```bash
pip install -e ".[dev]"
make up                 # Postgres in Docker
make data               # 30 days of messy landing files (+ real weather)
make backfill           # run the pipeline for Nov 1-30, in order
make test               # pytest
make ci                 # the CI steps on a fresh, throwaway Postgres
make dashboard          # Metabase on http://localhost:3000
```
Airflow: point `AIRFLOW__CORE__DAGS_FOLDER` at `dags/` and run `airflow standalone`.

## Layout
```
generator/   messy source data (riders react to real rain)
rideflow/    ingestion, weather client, SQL runner, quality gate, CLI
sql/         staging -> dims -> facts -> marts, plus data tests
dags/        Airflow DAG
tests/       unit + integration tests
```
