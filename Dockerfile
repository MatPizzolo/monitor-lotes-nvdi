FROM python:3.12-slim AS base
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY src ./src
COPY data ./data
RUN uv sync --frozen --no-dev
ENV PORT=8080
CMD ["uv", "run", "--no-sync", "uvicorn", "monitor.main:app", "--host", "0.0.0.0", "--port", "8080"]
