### Task 8: Dockerfile de la API

**Files:**
- Create: `Dockerfile`, `.dockerignore`

- [ ] **Step 1:** `Dockerfile`:

```dockerfile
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
```

`.dockerignore`: `frontend`, `tests`, `docs`, `.git`, `.venv`, `.env`, `node_modules`.

- [ ] **Step 2:** `make docker` → build OK. `docker run --rm -p 8080:8080 monitor-ndvi` y `curl localhost:8080/lotes` → `{"type": "FeatureCollection", "features": []}` (sin credenciales — la red de seguridad en pie).
- [ ] **Step 3:** Commit: `feat: API dockerfile`.

---

