### Task 1: Esqueleto del backend (pyproject, settings, app FastAPI, Makefile)

**Files:**
- Create: `pyproject.toml`, `src/monitor/__init__.py`, `src/monitor/settings.py`, `src/monitor/main.py`
- Modify: `Makefile`
- Test: `tests/test_settings.py`, `tests/__init__.py`

**Interfaces:**
- Produces: `monitor.settings.Settings` (campos `gee_service_account: str = ""`, `gee_key_path: str = ""`, `gee_project: str = ""`, `cors_origins: list[str]`), `monitor.main.app` (FastAPI con CORS).

- [ ] **Step 1:** `pyproject.toml`:

```toml
[project]
name = "monitor"
version = "0.1.0"
requires-python = ">=3.12"
dependencies = [
    "fastapi>=0.115",
    "uvicorn[standard]>=0.30",
    "pydantic>=2.8",
    "pydantic-settings>=2.4",
    "numpy>=2.0",
    "scipy>=1.14",
    "earthengine-api>=1.5",
]

[dependency-groups]
dev = ["pytest>=8", "httpx>=0.27", "ruff>=0.6"]

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["src/monitor"]

[tool.ruff]
line-length = 100
target-version = "py312"

[tool.pytest.ini_options]
testpaths = ["tests"]
pythonpath = ["."]
```

- [ ] **Step 2:** Test que falla (`tests/test_settings.py`):

```python
from monitor.settings import Settings

def test_settings_work_without_gee_credentials():
    s = Settings(_env_file=None)
    assert s.gee_service_account == ""
    assert s.gee_key_path == ""
    assert "http://localhost:3000" in s.cors_origins
```

- [ ] **Step 3:** `uv sync && uv run pytest` → FAIL (módulo no existe).
- [ ] **Step 4:** Implementar `settings.py`:

```python
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """App configuration. GEE credentials are optional on purpose:
    the API must boot and serve precomputed data without them."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    gee_service_account: str = ""
    gee_key_path: str = ""
    gee_project: str = ""
    cors_origins: list[str] = ["http://localhost:3000"]


settings = Settings()
```

y `main.py`:

```python
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from monitor.settings import settings

app = FastAPI(title="Monitor NDVI de Lotes", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)
```

- [ ] **Step 5:** `uv run pytest` → PASS.
- [ ] **Step 6:** Makefile (reemplazar contenido si es stub):

```makefile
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
```

- [ ] **Step 7:** `make lint` limpio. Commit: `feat: backend skeleton with optional GEE settings`.

---

