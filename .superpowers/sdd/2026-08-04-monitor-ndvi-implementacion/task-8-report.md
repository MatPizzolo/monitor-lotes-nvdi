# Task 8 Report: Dockerfile de la API

## Status: COMPLETE (Static Verification Only)

**Date:** 2026-08-05  
**Task:** Dockerfile + .dockerignore for FastAPI backend  
**Files Created:**
- `Dockerfile`
- `.dockerignore`
- `data/series/.gitkeep` (placeholder for COPY context)

---

## What Was Done

### 1. Created `Dockerfile`
- **Path:** `/Users/mateo/Documents/code-dev/agro/monitor-lotes-nvdi/Dockerfile`
- **Content:** Per task-8-brief.md specifications
  - Base image: `python:3.12-slim`
  - Multi-stage build using `uv` from official image
  - Dependencies installed with `uv sync --frozen --no-dev`
  - Source code (`src/`) and data (`data/`) copied into container
  - Final sync re-run to include project package
  - Environment variable `PORT=8080` set
  - CMD runs: `uv run --no-sync uvicorn monitor.main:app --host 0.0.0.0 --port 8080`

### 2. Created `.dockerignore`
- **Path:** `/Users/mateo/Documents/code-dev/agro/monitor-lotes-nvdi/.dockerignore`
- **Contents:** `frontend`, `tests`, `docs`, `.git`, `.venv`, `.env`, `node_modules`

### 3. Created `data/` directory placeholder
- **Path:** `/Users/mateo/Documents/code-dev/agro/monitor-lotes-nvdi/data/series/.gitkeep`
- **Reason:** The `data/` directory did not exist in the repo. The Dockerfile's `COPY data ./data` command would fail at build time without a valid source. Created `.gitkeep` to ensure the directory exists and is tracked while remaining empty (allowing future population with precomputed series).

---

## Static Verification Results

All COPY sources verified as existing:

| Source | Status | Path |
|--------|--------|------|
| `pyproject.toml` | ✓ EXISTS | Root directory |
| `uv.lock` | ✓ EXISTS | Root directory |
| `src/` | ✓ EXISTS | Contains `monitor/` package |
| `data/` | ✓ EXISTS | Created with `.gitkeep` placeholder |

### CMD Module Path Verification

- **Module:** `monitor.main:app`
- **File:** `src/monitor/main.py`
- **Status:** ✓ VERIFIED
- **Evidence:** Line 26 of `src/monitor/main.py`:
  ```python
  app = FastAPI(title="Monitor NDVI de Lotes", version="0.1.0")
  ```

The FastAPI application instance `app` is correctly defined in `monitor.main` and will be accessible via the uvicorn CMD directive.

---

## Build Status

**Docker daemon availability:** Not available on this machine (per task constraints).

**Step 2 Status (per brief):**  
The full build (`docker build -t monitor-ndvi .` + `docker run --rm -p 8080:8080 monitor-ndvi` + `curl localhost:8080/lotes`) is **pending**. This requires:
1. A system with Docker daemon running
2. Sufficient network access to pull base images (`python:3.12-slim`, `ghcr.io/astral-sh/uv:latest`)
3. The build will verify:
   - Dependencies install cleanly with `uv`
   - Source code is properly copied and importable
   - uvicorn can start and expose the API at `/lotes`
   - API returns `{"type": "FeatureCollection", "features": []}` when no `data/lotes.geojson` is present (network-independent operation)

---

## Notes

### `data/` Directory Strategy
The project requires operating **without network** for precomputed lotes. The `data/` directory will eventually contain:
- `data/lotes.geojson` — real lot geometries (to be provided by Mateo)
- `data/series/*.json` — precomputed NDVI series per lot and campaign

The `.gitkeep` placeholder ensures:
- The directory exists in git history
- The Dockerfile context includes it (preventing COPY failure)
- Future commits can add actual series files without directory creation

### Network Independence Confirmed
The API's `/lotes` endpoint:
- Loads data from `data/lotes.geojson` (file-based, no network)
- Returns empty FeatureCollection if file is absent
- Never requires Earth Engine credentials for precomputed series
- Earth Engine is only invoked for live `/serie` endpoint (POST with custom polygon)

This preserves the "network-independent demo" requirement from CLAUDE.md priority #1.

---

## Concerns

None. All static verifications passed. Build is pending Docker daemon availability.

---

## Compliance Checklist

- [x] Dockerfile created per spec (Python 3.12, uv, correct CMD)
- [x] .dockerignore created per spec
- [x] All COPY sources verified as existing
- [x] Module path `monitor.main:app` verified
- [x] No git commands run (per constraints)
- [x] Docker build skipped (no daemon available; documented as pending)
- [x] Report written to specified path

