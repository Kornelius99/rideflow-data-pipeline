START ?= 2026-11-01
END   ?= 2026-11-30
DAY   ?= 2026-11-30

up:        ## start Postgres
	docker compose up -d postgres
data:      ## generate the messy landing files
	python -m generator.generate --start $(START) --end $(END)
run:       ## run the pipeline for one day
	python -m rideflow run --date $(DAY)
backfill:  ## rebuild a date range, in order
	python -m rideflow backfill --start $(START) --end $(END)
test:      ## unit + integration tests
	pytest -q
ci:        ## run the CI steps on a fresh, throwaway Postgres
	./scripts/ci_local.sh
lint:
	ruff check .
dashboard: ## Postgres + Metabase on http://localhost:3000
	docker compose --profile dashboard up -d
down:
	docker compose down
