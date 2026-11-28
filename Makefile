.PHONY: up dev test
up:    ## start with Docker, the way the judges do
	docker compose up --build
dev:   ## start without Docker
	uvicorn app.main:app --reload --port 8000
test:  ## run every test (no keys, no network)
	python -m pytest -q
