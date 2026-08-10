install:
	uv sync

dev:
	uv run uvicorn monitor.main:app --reload --port 8000

test:
	uv run pytest

lint:
	uv run ruff check src tests scripts && uv run ruff format --check src tests scripts

precompute:
	uv run python scripts/precompute.py

docker:
	docker build -t monitor-ndvi .
