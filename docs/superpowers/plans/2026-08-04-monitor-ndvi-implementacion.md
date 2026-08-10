# Monitor NDVI de Lotes — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Backend FastAPI (API-only) + frontend Next.js/Tailwind en Vercel que muestran la curva NDVI de lotes agrícolas con detección heurística de doble cultivo, funcionando sin red para los lotes precomputados.

**Architecture:** FastAPI en Cloud Run expone solo la API (cálculo en vivo contra Earth Engine, fenología, tiles). El frontend Next.js empaqueta `data/lotes.geojson` y `data/series/` en el build y los sirve estáticos desde Vercel; solo llama a la API para el dibujo en vivo. `fenologia.py` es puro; Earth Engine vive confinado en `ee_client.py` y `ndvi.py`.

**Tech Stack:** Python 3.12 + uv, FastAPI, Pydantic v2, numpy/scipy, earthengine-api · Next.js (App Router) + TypeScript + Tailwind, Leaflet, uPlot.

## Global Constraints

- Python 3.12, deps con `uv`. Type hints en todo. Pydantic v2.
- Ningún test toca la red ni necesita credenciales de GEE.
- `ee` solo se importa en `src/monitor/ee_client.py` y `src/monitor/ndvi.py` (y `scripts/precompute.py`).
- `fenologia.py` puro: sin red, sin estado, sin Earth Engine.
- Código/comentarios en inglés; strings visibles al usuario en español rioplatense con voseo.
- Frontend: presupuesto < 500 KB transferidos en carga inicial; Leaflet/uPlot/dibujo por `dynamic import` con `ssr: false`; sin librerías de componentes.
- No inventar geometrías de lotes: sin `data/lotes.geojson` real, la app muestra estado vacío con TODO.
- La app (frontend y API) arranca y sirve lo precomputado **sin credenciales de Earth Engine**.
- NDVI redondeado a 3 decimales; fechas ISO-8601; campaña = 1 jul → 30 jun.

---

### Task 0: Git init y commit de documentación

**Files:**
- Existing: `README.md`, `CLAUDE.md`, `docs/`, `Makefile`, `.gitignore`, `.env.example`, `LICENSE`

- [ ] **Step 1:** `git init -b main` en la raíz del repo.
- [ ] **Step 2:** Verificar que `.gitignore` cubre `.env`, `*.json` de keys (patrón `*-key.json` o ruta de key), `node_modules/`, `.next/`, `frontend/public/data/`, `__pycache__/`, `.venv/`. Agregar lo que falte (en particular `frontend/public/data/` — es artefacto de build).
- [ ] **Step 3:** `git add -A && git commit -m "docs: project spec, domain and infra docs"`

---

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

### Task 2: Esquemas Pydantic del contrato de API

**Files:**
- Create: `src/monitor/schemas.py`
- Test: `tests/test_schemas.py`

**Interfaces:**
- Produces (los usan Tasks 3-8):
  - `Punto(fecha: date, ndvi: float, sd: float, pixeles: int)`
  - `Etiqueta = Literal["cereal-invierno", "cultivo-primera", "cultivo-segunda"]`
  - `Pico(fecha: date, ndvi: float, prominencia: float, etiqueta: Etiqueta, observaciones: int)`
  - `Fenologia(picos: list[Pico], doble_cultivo: bool)`
  - `CampanaSerie(campana: str, puntos: list[Punto], fenologia: Fenologia, borde_no_recortado: bool = False)`
  - `SerieResponse(esquema: int, lote_id: str | None, generado_en: datetime, pipeline: PipelineInfo, campanas: list[CampanaSerie])`
  - `PipelineInfo(coleccion: str, mascara: str, cs_umbral: float, buffer_m: int, fraccion_minima_pixeles: float)`
  - `SerieRequest(geometria: dict, campanas: list[str])` — valida formato `^\d{4}/\d{2}$` y que el segundo año sea consecutivo
  - `FenologiaRequest(campana: str, puntos: list[PuntoFenologia])` con `PuntoFenologia(fecha: date, ndvi: float)`

- [ ] **Step 1:** Test que falla:

```python
import pytest
from pydantic import ValidationError
from monitor.schemas import SerieRequest, Pico
from datetime import date

POLY = {"type": "Polygon", "coordinates": [[[-64.3, -33.1], [-64.3, -33.12], [-64.28, -33.12], [-64.3, -33.1]]]}

def test_serie_request_accepts_valid_campana():
    r = SerieRequest(geometria=POLY, campanas=["2022/23"])
    assert r.campanas == ["2022/23"]

@pytest.mark.parametrize("bad", ["2022", "22/23", "2022/24", "2022-23"])
def test_serie_request_rejects_malformed_campana(bad):
    with pytest.raises(ValidationError):
        SerieRequest(geometria=POLY, campanas=[bad])

def test_pico_rounds_ndvi_to_3_decimals():
    p = Pico(fecha=date(2022, 10, 5), ndvi=0.75349, prominencia=0.31111,
             etiqueta="cereal-invierno", observaciones=9)
    assert p.ndvi == 0.753
```

- [ ] **Step 2:** `uv run pytest tests/test_schemas.py` → FAIL.
- [ ] **Step 3:** Implementar `schemas.py`:

```python
import re
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, field_validator

Etiqueta = Literal["cereal-invierno", "cultivo-primera", "cultivo-segunda"]

CAMPANA_RE = re.compile(r"^(\d{4})/(\d{2})$")


def _round3(v: float) -> float:
    return round(v, 3)


class Punto(BaseModel):
    fecha: date
    ndvi: float
    sd: float
    pixeles: int

    @field_validator("ndvi", "sd")
    @classmethod
    def _round(cls, v: float) -> float:
        return _round3(v)


class PuntoFenologia(BaseModel):
    fecha: date
    ndvi: float


class Pico(BaseModel):
    fecha: date
    ndvi: float
    prominencia: float
    etiqueta: Etiqueta
    observaciones: int

    @field_validator("ndvi", "prominencia")
    @classmethod
    def _round(cls, v: float) -> float:
        return _round3(v)


class Fenologia(BaseModel):
    picos: list[Pico]
    doble_cultivo: bool


class CampanaSerie(BaseModel):
    campana: str
    puntos: list[Punto]
    fenologia: Fenologia
    borde_no_recortado: bool = False


class PipelineInfo(BaseModel):
    coleccion: str
    mascara: str
    cs_umbral: float
    buffer_m: int
    fraccion_minima_pixeles: float


class SerieResponse(BaseModel):
    esquema: int = 1
    lote_id: str | None = None
    generado_en: datetime
    pipeline: PipelineInfo
    campanas: list[CampanaSerie]


def validar_campana(value: str) -> str:
    m = CAMPANA_RE.match(value)
    if not m:
        raise ValueError(f"Campaña inválida: {value!r}. Formato esperado: 2022/23")
    start, end2 = int(m.group(1)), int(m.group(2))
    if (start + 1) % 100 != end2:
        raise ValueError(f"Campaña inválida: {value!r}. Los años deben ser consecutivos")
    return value


class SerieRequest(BaseModel):
    geometria: dict
    campanas: list[str]

    @field_validator("campanas")
    @classmethod
    def _valid(cls, v: list[str]) -> list[str]:
        return [validar_campana(c) for c in v]


class FenologiaRequest(BaseModel):
    campana: str
    puntos: list[PuntoFenologia]

    @field_validator("campana")
    @classmethod
    def _valid(cls, v: str) -> str:
        return validar_campana(v)
```

- [ ] **Step 4:** `uv run pytest tests/test_schemas.py` → PASS. `make lint`.
- [ ] **Step 5:** Commit: `feat: pydantic schemas for API contract`.

---

### Task 3: `fenologia.py` — grilla, suavizado, picos, etiquetas (SPEC §4)

**Files:**
- Create: `src/monitor/fenologia.py`, `tests/conftest.py`
- Test: `tests/test_fenologia.py`

**Interfaces:**
- Consumes: `monitor.schemas.Fenologia`, `Pico`, `Etiqueta`.
- Produces:
  - `analyze_campaign(fechas: list[date], ndvi: list[float], campana: str) -> Fenologia`
  - Constantes: `GRID_DAYS = 10`, `MIN_PROMINENCE = 0.15`, `MIN_PEAK_NDVI = 0.45`, `MIN_SEPARATION_DAYS = 60`
  - `campaign_start_year("2022/23") -> 2022`

- [ ] **Step 1:** Fixtures sintéticas deterministas en `tests/conftest.py` (series fijas, sin red):

```python
from datetime import date, timedelta
import numpy as np
import pytest


def _gauss_series(start: date, end: date, bumps: list[tuple[date, float, int]],
                  base: float = 0.2, step: int = 10) -> tuple[list[date], list[float]]:
    """Synthetic NDVI series: baseline + gaussian bumps (center, height, sigma_days)."""
    fechas, valores = [], []
    d = start
    while d <= end:
        v = base
        for center, height, sigma in bumps:
            v += height * float(np.exp(-((d - center).days ** 2) / (2 * sigma**2)))
        fechas.append(d)
        valores.append(round(v, 3))
        d += timedelta(days=step)
    return fechas, valores


@pytest.fixture
def serie_doble_cultivo():
    """Trigo (pico ~10 oct) + soja de segunda (pico ~10 mar). Campaña 2022/23."""
    return _gauss_series(date(2022, 7, 4), date(2023, 6, 25),
                         [(date(2022, 10, 10), 0.55, 25), (date(2023, 3, 10), 0.5, 30)])


@pytest.fixture
def serie_un_pico():
    """Soja de primera, pico ~15 ene. Campaña 2022/23."""
    return _gauss_series(date(2022, 7, 4), date(2023, 6, 25),
                         [(date(2023, 1, 15), 0.65, 35)])


@pytest.fixture
def serie_sequia():
    """Campaña aplastada: nunca supera 0.45."""
    return _gauss_series(date(2022, 7, 4), date(2023, 6, 25),
                         [(date(2023, 1, 15), 0.2, 35)], base=0.18)
```

- [ ] **Step 2:** Test que falla (`tests/test_fenologia.py`):

```python
from monitor.fenologia import analyze_campaign, campaign_start_year


def test_campaign_start_year():
    assert campaign_start_year("2022/23") == 2022


def test_double_crop_detected(serie_doble_cultivo):
    fechas, ndvi = serie_doble_cultivo
    r = analyze_campaign(fechas, ndvi, "2022/23")
    assert r.doble_cultivo is True
    etiquetas = {p.etiqueta for p in r.picos}
    assert "cereal-invierno" in etiquetas
    assert "cultivo-segunda" in etiquetas


def test_single_peak_is_not_double_crop(serie_un_pico):
    fechas, ndvi = serie_un_pico
    r = analyze_campaign(fechas, ndvi, "2022/23")
    assert r.doble_cultivo is False
    assert len(r.picos) == 1
    assert r.picos[0].etiqueta == "cultivo-primera"


def test_drought_has_no_peaks(serie_sequia):
    fechas, ndvi = serie_sequia
    r = analyze_campaign(fechas, ndvi, "2022/23")
    assert r.picos == []
    assert r.doble_cultivo is False


def test_gaps_do_not_break_detection(serie_doble_cultivo):
    fechas, ndvi = serie_doble_cultivo
    # drop a 40-day window to simulate clouds
    keep = [(f, v) for f, v in zip(fechas, ndvi) if not (f.month == 9 and f.day < 25)]
    fechas2, ndvi2 = [f for f, _ in keep], [v for _, v in keep]
    r = analyze_campaign(fechas2, ndvi2, "2022/23")
    assert r.doble_cultivo is True
```

- [ ] **Step 3:** `uv run pytest tests/test_fenologia.py` → FAIL.
- [ ] **Step 4:** Implementar `fenologia.py` (puro; solo numpy/scipy/schemas):

```python
"""Phenology heuristics over an NDVI series shape.

This is NOT a trained classifier. Peaks are detected on the smoothed curve
and labeled by their calendar window inside the campaign (SPEC §4).
"""

from datetime import date, timedelta

import numpy as np
from scipy.signal import find_peaks, medfilt, savgol_filter

from monitor.schemas import Etiqueta, Fenologia, Pico

GRID_DAYS = 10
SMOOTH_WINDOW = 5
SMOOTH_POLY = 2
MIN_PROMINENCE = 0.15
MIN_PEAK_NDVI = 0.45
MIN_SEPARATION_DAYS = 60
OBS_SUPPORT_DAYS = 30  # raw observations within ±30d back a peak


def campaign_start_year(campana: str) -> int:
    return int(campana.split("/")[0])


def _to_grid(fechas: list[date], ndvi: list[float]) -> tuple[list[date], np.ndarray]:
    """Interpolate to a regular 10-day grid over the observed span."""
    xs = np.array([f.toordinal() for f in fechas], dtype=float)
    ys = np.array(ndvi, dtype=float)
    grid_x = np.arange(xs[0], xs[-1] + 1, GRID_DAYS)
    grid_y = np.interp(grid_x, xs, ys)
    return [date.fromordinal(int(x)) for x in grid_x], grid_y


def _smooth(values: np.ndarray) -> np.ndarray:
    if len(values) < SMOOTH_WINDOW:
        return values
    return savgol_filter(medfilt(values, 3), SMOOTH_WINDOW, SMOOTH_POLY)


def _label(d: date, start_year: int) -> Etiqueta | None:
    y = start_year
    if date(y, 9, 1) <= d <= date(y, 11, 15):
        return "cereal-invierno"
    if date(y, 12, 15) <= d < date(y + 1, 2, 15):
        return "cultivo-primera"
    if date(y + 1, 2, 15) <= d <= date(y + 1, 4, 15):
        return "cultivo-segunda"
    return None


def analyze_campaign(fechas: list[date], ndvi: list[float], campana: str) -> Fenologia:
    if len(fechas) < SMOOTH_WINDOW:
        return Fenologia(picos=[], doble_cultivo=False)

    grid_fechas, grid_ndvi = _to_grid(fechas, ndvi)
    smooth = _smooth(grid_ndvi)

    idx, props = find_peaks(
        smooth,
        prominence=MIN_PROMINENCE,
        distance=max(1, MIN_SEPARATION_DAYS // GRID_DAYS),
        height=MIN_PEAK_NDVI,
    )

    picos: list[Pico] = []
    for i, peak_i in enumerate(idx):
        d = grid_fechas[peak_i]
        etiqueta = _label(d, campaign_start_year(campana))
        if etiqueta is None:
            continue
        support = sum(1 for f in fechas if abs((f - d).days) <= OBS_SUPPORT_DAYS)
        picos.append(
            Pico(
                fecha=d,
                ndvi=float(smooth[peak_i]),
                prominencia=float(props["prominences"][i]),
                etiqueta=etiqueta,
                observaciones=support,
            )
        )

    etiquetas = {p.etiqueta for p in picos}
    doble = "cereal-invierno" in etiquetas and "cultivo-segunda" in etiquetas
    return Fenologia(picos=picos, doble_cultivo=doble)
```

- [ ] **Step 5:** `uv run pytest tests/test_fenologia.py` → PASS (ajustar sigma de las fixtures solo si un umbral real lo exige; los umbrales de SPEC no se tocan).
- [ ] **Step 6:** `make lint`. Commit: `feat: phenology heuristics (grid, smoothing, peaks, labels)`.

---

### Task 4: `geo.py` — validaciones de geometría sin Earth Engine (SPEC §2, POST /serie)

**Files:**
- Create: `src/monitor/geo.py`
- Test: `tests/test_geo.py`

**Interfaces:**
- Produces:
  - `class GeometriaInvalida(ValueError)` con mensaje en español (se muestra tal cual en la interfaz)
  - `validar_poligono(geom: dict) -> None` — levanta `GeometriaInvalida` si no cumple
  - `superficie_ha(geom: dict) -> float`
- Reglas: `Polygon` cerrado y simple, superficie 1–2000 ha, centroide dentro de Argentina (bbox lat −55..−21.7, lon −73.6..−53.6).

- [ ] **Step 1:** Test que falla:

```python
import pytest
from monitor.geo import GeometriaInvalida, superficie_ha, validar_poligono

# ~100 ha square near Río Cuarto (0.01° ≈ 1.1 km at this latitude for lat; lon scaled)
SQUARE = {"type": "Polygon", "coordinates": [[
    [-64.35, -33.10], [-64.35, -33.109], [-64.339, -33.109], [-64.339, -33.10], [-64.35, -33.10],
]]}

def test_superficie_reasonable():
    assert 80 < superficie_ha(SQUARE) < 130

def test_valid_polygon_passes():
    validar_poligono(SQUARE)

def test_open_ring_rejected():
    bad = {"type": "Polygon", "coordinates": [[[-64.3, -33.1], [-64.3, -33.11], [-64.29, -33.11]]]}
    with pytest.raises(GeometriaInvalida, match="cerrado"):
        validar_poligono(bad)

def test_too_small_rejected():
    tiny = {"type": "Polygon", "coordinates": [[
        [-64.3, -33.1], [-64.3, -33.1003], [-64.2997, -33.1003], [-64.3, -33.1]]]}
    with pytest.raises(GeometriaInvalida, match="1 ha"):
        validar_poligono(tiny)

def test_outside_argentina_rejected():
    paris = {"type": "Polygon", "coordinates": [[
        [2.3, 48.85], [2.3, 48.86], [2.31, 48.86], [2.3, 48.85]]]}
    with pytest.raises(GeometriaInvalida, match="Argentina"):
        validar_poligono(paris)

def test_self_intersection_rejected():
    bowtie = {"type": "Polygon", "coordinates": [[
        [-64.35, -33.10], [-64.30, -33.15], [-64.30, -33.10], [-64.35, -33.15], [-64.35, -33.10]]]}
    with pytest.raises(GeometriaInvalida, match="simple"):
        validar_poligono(bowtie)
```

- [ ] **Step 2:** `uv run pytest tests/test_geo.py` → FAIL.
- [ ] **Step 3:** Implementar `geo.py` (área esférica por shoelace — sin dependencias nuevas):

```python
"""Geometry validation for user-drawn polygons. No Earth Engine here:
every check runs before spending EE quota (SPEC §2)."""

from math import radians, sin

EARTH_R = 6_371_008.8  # mean Earth radius, meters
ARG_LAT = (-55.1, -21.7)
ARG_LON = (-73.6, -53.6)
MIN_HA, MAX_HA = 1.0, 2000.0


class GeometriaInvalida(ValueError):
    """Message is user-facing Spanish; the API returns it verbatim in a 422."""


def _ring(geom: dict) -> list[list[float]]:
    if geom.get("type") != "Polygon" or not geom.get("coordinates"):
        raise GeometriaInvalida("La geometría tiene que ser un polígono.")
    return geom["coordinates"][0]


def superficie_ha(geom: dict) -> float:
    ring = _ring(geom)
    area = 0.0
    for (lon1, lat1), (lon2, lat2) in zip(ring, ring[1:]):
        area += radians(lon2 - lon1) * (2 + sin(radians(lat1)) + sin(radians(lat2)))
    return abs(area) * EARTH_R**2 / 2 / 10_000


def _segments_intersect(p1, p2, p3, p4) -> bool:
    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    d1, d2 = cross(p3, p4, p1), cross(p3, p4, p2)
    d3, d4 = cross(p1, p2, p3), cross(p1, p2, p4)
    return ((d1 > 0) != (d2 > 0)) and ((d3 > 0) != (d4 > 0))


def _is_simple(ring: list[list[float]]) -> bool:
    n = len(ring) - 1  # closed ring: last == first
    for i in range(n):
        for j in range(i + 1, n):
            if abs(i - j) in (0, 1) or (i == 0 and j == n - 1):
                continue  # adjacent segments share a vertex
            if _segments_intersect(ring[i], ring[i + 1], ring[j], ring[j + 1]):
                return False
    return True


def validar_poligono(geom: dict) -> None:
    ring = _ring(geom)
    if len(ring) < 4 or ring[0] != ring[-1]:
        raise GeometriaInvalida("El polígono tiene que estar cerrado.")
    if not _is_simple(ring):
        raise GeometriaInvalida("El polígono no puede cruzarse a sí mismo: tiene que ser simple.")
    ha = superficie_ha(geom)
    if ha < MIN_HA:
        raise GeometriaInvalida("El lote es muy chico: el mínimo es 1 ha.")
    if ha > MAX_HA:
        raise GeometriaInvalida("El lote es muy grande: el máximo es 2000 ha.")
    lons = [p[0] for p in ring]
    lats = [p[1] for p in ring]
    clon, clat = sum(lons) / len(lons), sum(lats) / len(lats)
    if not (ARG_LAT[0] <= clat <= ARG_LAT[1] and ARG_LON[0] <= clon <= ARG_LON[1]):
        raise GeometriaInvalida("El lote tiene que estar dentro de Argentina.")
```

Nota para el test de cierre: en `test_open_ring_rejected` el anillo abierto también tiene 3 puntos; el orden de chequeos (cierre antes que simplicidad) hace pasar el `match="cerrado"`.

- [ ] **Step 4:** `uv run pytest tests/test_geo.py` → PASS. `make lint`.
- [ ] **Step 5:** Commit: `feat: polygon validation without Earth Engine`.

---

### Task 5: `lotes.py` + endpoints precomputados (`GET /lotes`, `GET /lotes/{id}/serie`, `POST /fenologia`)

**Files:**
- Create: `src/monitor/lotes.py`
- Modify: `src/monitor/main.py`
- Test: `tests/test_api_precomputado.py`, fixtures `tests/fixtures/data/lotes.geojson`, `tests/fixtures/data/series/test-lote-01.json`

**Interfaces:**
- Consumes: `SerieResponse`, `FenologiaRequest`, `analyze_campaign`.
- Produces:
  - `lotes.load_lotes(data_dir: Path) -> dict` (FeatureCollection; vacía si falta el archivo)
  - `lotes.load_serie(data_dir: Path, lote_id: str) -> dict | None` (el JSON crudo del archivo — el contrato de DATOS.md dice que el archivo ES la respuesta)
  - `monitor.main.get_data_dir()` — dependency inyectable en tests con `app.dependency_overrides`
- Endpoints: `GET /lotes` (200 siempre), `GET /lotes/{id}/serie?campanas=` (404 español si no existe; filtra campañas si se piden), `POST /fenologia` (200 con `Fenologia`).

- [ ] **Step 1:** Crear fixtures. `tests/fixtures/data/lotes.geojson`:

```json
{
  "type": "FeatureCollection",
  "features": [
    {
      "type": "Feature",
      "properties": {
        "id": "test-lote-01", "nombre": "Lote de prueba", "localidad": "Río Cuarto",
        "provincia": "Córdoba", "region": "sur-cordoba", "superficie_ha": 100.0,
        "cultivo_tipico": "maíz", "notas_demo": "solo para tests"
      },
      "geometry": {"type": "Polygon", "coordinates": [[
        [-64.35, -33.10], [-64.35, -33.109], [-64.339, -33.109], [-64.339, -33.10], [-64.35, -33.10]
      ]]}
    }
  ]
}
```

`tests/fixtures/data/series/test-lote-01.json` (respetando `esquema`/`pipeline` de DATOS.md §1, dos campañas con 3 puntos cada una alcanza para el filtro):

```json
{
  "esquema": 1,
  "lote_id": "test-lote-01",
  "generado_en": "2026-08-04T12:00:00Z",
  "pipeline": {
    "coleccion": "COPERNICUS/S2_SR_HARMONIZED",
    "mascara": "GOOGLE/CLOUD_SCORE_PLUS/V1/S2_HARMONIZED",
    "cs_umbral": 0.6, "buffer_m": -20, "fraccion_minima_pixeles": 0.6
  },
  "campanas": [
    {"campana": "2022/23",
     "puntos": [{"fecha": "2022-07-04", "ndvi": 0.213, "sd": 0.041, "pixeles": 1284},
                {"fecha": "2022-10-12", "ndvi": 0.611, "sd": 0.05, "pixeles": 1290},
                {"fecha": "2023-03-10", "ndvi": 0.58, "sd": 0.047, "pixeles": 1275}],
     "fenologia": {"picos": [], "doble_cultivo": false}},
    {"campana": "2023/24",
     "puntos": [{"fecha": "2023-07-08", "ndvi": 0.25, "sd": 0.03, "pixeles": 1280}],
     "fenologia": {"picos": [], "doble_cultivo": false}}
  ]
}
```

- [ ] **Step 2:** Test que falla:

```python
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from monitor.main import app, get_data_dir

FIXTURES = Path(__file__).parent / "fixtures" / "data"


@pytest.fixture
def client():
    app.dependency_overrides[get_data_dir] = lambda: FIXTURES
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_lotes_returns_feature_collection(client):
    r = client.get("/lotes")
    assert r.status_code == 200
    assert r.json()["features"][0]["properties"]["id"] == "test-lote-01"


def test_lotes_empty_when_no_geojson(tmp_path):
    app.dependency_overrides[get_data_dir] = lambda: tmp_path
    r = TestClient(app).get("/lotes")
    app.dependency_overrides.clear()
    assert r.status_code == 200
    assert r.json() == {"type": "FeatureCollection", "features": []}


def test_serie_served_verbatim(client):
    r = client.get("/lotes/test-lote-01/serie")
    assert r.status_code == 200
    assert r.json()["esquema"] == 1
    assert len(r.json()["campanas"]) == 2


def test_serie_filters_campanas(client):
    r = client.get("/lotes/test-lote-01/serie", params={"campanas": "2022/23"})
    assert [c["campana"] for c in r.json()["campanas"]] == ["2022/23"]


def test_serie_404_in_spanish(client):
    r = client.get("/lotes/nope/serie")
    assert r.status_code == 404
    assert "lote" in r.json()["detail"].lower()


def test_fenologia_endpoint(client, serie_doble_cultivo):
    fechas, ndvi = serie_doble_cultivo
    body = {"campana": "2022/23",
            "puntos": [{"fecha": f.isoformat(), "ndvi": v} for f, v in zip(fechas, ndvi)]}
    r = client.post("/fenologia", json=body)
    assert r.status_code == 200
    assert r.json()["doble_cultivo"] is True
```

- [ ] **Step 3:** `uv run pytest tests/test_api_precomputado.py` → FAIL.
- [ ] **Step 4:** Implementar `lotes.py`:

```python
"""Reference lots and precomputed series. Files only — no network, no DB.
The serie file IS the response (DATOS.md §1): no transformation in between."""

import json
from pathlib import Path


def load_lotes(data_dir: Path) -> dict:
    path = data_dir / "lotes.geojson"
    if not path.exists():
        # Safety net: the app must keep working before Mateo draws the real lots
        return {"type": "FeatureCollection", "features": []}
    return json.loads(path.read_text())


def load_serie(data_dir: Path, lote_id: str) -> dict | None:
    path = data_dir / "series" / f"{lote_id}.json"
    if not path.exists():
        return None
    return json.loads(path.read_text())
```

y en `main.py` agregar:

```python
from pathlib import Path
from typing import Annotated

from fastapi import Depends, HTTPException, Query

from monitor import lotes
from monitor.fenologia import analyze_campaign
from monitor.schemas import Fenologia, FenologiaRequest

DATA_DIR = Path(__file__).resolve().parents[2] / "data"


def get_data_dir() -> Path:
    return DATA_DIR


@app.get("/lotes")
def get_lotes(data_dir: Annotated[Path, Depends(get_data_dir)]) -> dict:
    return lotes.load_lotes(data_dir)


@app.get("/lotes/{lote_id}/serie")
def get_serie(
    lote_id: str,
    data_dir: Annotated[Path, Depends(get_data_dir)],
    campanas: str | None = Query(default=None, description="ej: 2022/23,2023/24"),
) -> dict:
    serie = lotes.load_serie(data_dir, lote_id)
    if serie is None:
        raise HTTPException(404, detail=f"No encontramos el lote {lote_id!r}.")
    if campanas:
        wanted = set(campanas.split(","))
        serie = {**serie, "campanas": [c for c in serie["campanas"] if c["campana"] in wanted]}
    return serie


@app.post("/fenologia")
def post_fenologia(req: FenologiaRequest) -> Fenologia:
    fechas = [p.fecha for p in req.puntos]
    valores = [p.ndvi for p in req.puntos]
    return analyze_campaign(fechas, valores, req.campana)
```

- [ ] **Step 5:** `uv run pytest` → PASS (toda la suite). `make lint`.
- [ ] **Step 6:** Commit: `feat: precomputed endpoints and pure phenology endpoint`.

---

### Task 6: `ee_client.py`, `ndvi.py` y `POST /serie` con inyección (sin red en tests)

**Files:**
- Create: `src/monitor/pipeline_info.py`, `src/monitor/ee_client.py`, `src/monitor/ndvi.py`
- Modify: `src/monitor/main.py`
- Test: `tests/test_api_serie_viva.py`

**Interfaces:**
- Consumes: `validar_poligono`, `GeometriaInvalida`, `analyze_campaign`, schemas.
- Produces:
  - `ee_client.is_configured() -> bool` (True si las 3 vars de settings están), `ee_client.initialize() -> None` (idempotente)
  - `ndvi.serie_campana(geom: dict, campana: str) -> tuple[list[dict], bool]` — lista de puntos `{fecha, ndvi, sd, pixeles}` + flag `borde_no_recortado`. **Única función que toca EE junto a tiles.**
  - `ndvi.tiles_url(campana: str, fecha: str) -> str`
  - En `main.py`: dependency `get_serie_fn()` que devuelve `ndvi.serie_campana` — los tests la overridean con un stub. Caché en memoria `dict[str, dict]` con clave `sha256(geojson canonical + campañas)`.

- [ ] **Step 1:** Test que falla (nunca importa `ee` ni usa credenciales):

```python
import pytest
from fastapi.testclient import TestClient

from monitor.main import app, get_serie_fn

POLY = {"type": "Polygon", "coordinates": [[
    [-64.35, -33.10], [-64.35, -33.109], [-64.339, -33.109], [-64.339, -33.10], [-64.35, -33.10]]]}


def fake_serie(geom, campana):
    return ([{"fecha": "2022-10-12", "ndvi": 0.61, "sd": 0.05, "pixeles": 900}], False)


@pytest.fixture
def client():
    app.dependency_overrides[get_serie_fn] = lambda: fake_serie
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_serie_viva_happy_path(client):
    r = client.post("/serie", json={"geometria": POLY, "campanas": ["2022/23"]})
    assert r.status_code == 200
    body = r.json()
    assert body["campanas"][0]["campana"] == "2022/23"
    assert body["campanas"][0]["puntos"][0]["ndvi"] == 0.61
    assert "fenologia" in body["campanas"][0]


def test_serie_viva_validates_before_computing(client):
    open_ring = {"type": "Polygon", "coordinates": [[[-64.3, -33.1], [-64.3, -33.11], [-64.29, -33.11]]]}
    r = client.post("/serie", json={"geometria": open_ring, "campanas": ["2022/23"]})
    assert r.status_code == 422
    assert "cerrado" in r.json()["detail"]


def test_serie_viva_503_without_credentials():
    # No override: real dependency, no GEE credentials in test env
    r = TestClient(app).post("/serie", json={"geometria": POLY, "campanas": ["2022/23"]})
    assert r.status_code == 503
    assert "lista" in r.json()["detail"]  # message points to the precomputed list


def test_serie_viva_uses_cache(client):
    calls = []

    def counting(geom, campana):
        calls.append(campana)
        return fake_serie(geom, campana)

    app.dependency_overrides[get_serie_fn] = lambda: counting
    c = TestClient(app)
    c.post("/serie", json={"geometria": POLY, "campanas": ["2022/23"]})
    c.post("/serie", json={"geometria": POLY, "campanas": ["2022/23"]})
    assert len(calls) == 1
```

- [ ] **Step 2:** `uv run pytest tests/test_api_serie_viva.py` → FAIL.
- [ ] **Step 3:** Implementar `src/monitor/pipeline_info.py` (constantes del pipeline SIN importar `ee` — así `main.py` y `precompute.py` las usan sin cargar Earth Engine):

```python
"""Pipeline parameters, recorded verbatim in every serie file (DATOS.md §1).
No `ee` import here: main.py and tests must load this offline."""

COLECCION = "COPERNICUS/S2_SR_HARMONIZED"
MASCARA = "GOOGLE/CLOUD_SCORE_PLUS/V1/S2_HARMONIZED"
CS_UMBRAL = 0.60
BUFFER_M = -20
FRACCION_MINIMA_PIXELES = 0.60
PIXEL_M2 = 100  # Sentinel-2: 10m x 10m

PIPELINE_INFO = {
    "coleccion": COLECCION,
    "mascara": MASCARA,
    "cs_umbral": CS_UMBRAL,
    "buffer_m": BUFFER_M,
    "fraccion_minima_pixeles": FRACCION_MINIMA_PIXELES,
}
```

Luego implementar `ee_client.py`:

```python
"""Earth Engine initialization. The ONLY modules importing `ee` are this one
and ndvi.py — keeps everything else testable offline (CLAUDE.md)."""

import ee

from monitor.settings import settings

_initialized = False


def is_configured() -> bool:
    return bool(settings.gee_service_account and settings.gee_key_path and settings.gee_project)


def initialize() -> None:
    global _initialized
    if _initialized:
        return
    credentials = ee.ServiceAccountCredentials(settings.gee_service_account, settings.gee_key_path)
    ee.Initialize(credentials, project=settings.gee_project)
    _initialized = True
```

- [ ] **Step 4:** Implementar `ndvi.py` (pipeline exacto de SPEC §3, en orden):

```python
"""NDVI pipeline against Earth Engine (SPEC §3). Order matters:
filter → shrink 20m → Cloud Score+ mask → NDVI → reduce mean/std/count → QC → sort."""

from datetime import date

import ee

from monitor import ee_client
from monitor.fenologia import campaign_start_year
from monitor.pipeline_info import (
    BUFFER_M,
    COLECCION,
    CS_UMBRAL,
    FRACCION_MINIMA_PIXELES,
    MASCARA,
    PIXEL_M2,
)


def _campaign_range(campana: str) -> tuple[str, str]:
    y = campaign_start_year(campana)
    return f"{y}-07-01", f"{y + 1}-06-30"


def serie_campana(geom: dict, campana: str) -> tuple[list[dict], bool]:
    ee_client.initialize()
    start, end = _campaign_range(campana)
    region = ee.Geometry(geom)
    shrunk = region.buffer(BUFFER_M)
    # buffer(-20) can empty a small lot: fall back to the original and flag it
    borde_no_recortado = bool(ee.Number(shrunk.area()).lte(0).getInfo())
    if borde_no_recortado:
        shrunk = region

    expected = shrunk.area().divide(PIXEL_M2)

    s2 = ee.ImageCollection(COLECCION).filterBounds(region).filterDate(start, end)
    cs = ee.ImageCollection(MASCARA)
    linked = s2.linkCollection(cs, ["cs"])

    def to_point(img: ee.Image) -> ee.Feature:
        masked = img.updateMask(img.select("cs").gte(CS_UMBRAL))
        ndvi = masked.normalizedDifference(["B8", "B4"]).rename("ndvi")
        stats = ndvi.reduceRegion(
            reducer=ee.Reducer.mean().combine(ee.Reducer.stdDev(), sharedInputs=True)
            .combine(ee.Reducer.count(), sharedInputs=True),
            geometry=shrunk, scale=10, maxPixels=1e9,
        )
        return ee.Feature(None, {
            "fecha": img.date().format("YYYY-MM-dd"),
            "ndvi": stats.get("ndvi_mean"),
            "sd": stats.get("ndvi_stdDev"),
            "pixeles": stats.get("ndvi_count"),
            "esperados": expected,
        })

    feats = linked.map(to_point).getInfo()["features"]
    puntos = []
    for f in feats:
        p = f["properties"]
        if p["ndvi"] is None or p["pixeles"] is None:
            continue
        if p["pixeles"] < FRACCION_MINIMA_PIXELES * p["esperados"]:
            continue  # QC: half-cloudy image would fake a dip (SPEC §3.5)
        puntos.append({
            "fecha": p["fecha"], "ndvi": round(p["ndvi"], 3),
            "sd": round(p["sd"] or 0.0, 3), "pixeles": int(p["pixeles"]),
        })
    puntos.sort(key=lambda x: x["fecha"])
    return puntos, borde_no_recortado


def tiles_url(campana: str, fecha: str) -> str:
    ee_client.initialize()
    start, end = _campaign_range(campana)
    img = (
        ee.ImageCollection(COLECCION)
        .filterDate(max(start, fecha), min(end, fecha + "T23:59:59"))
        .map(lambda i: i.normalizedDifference(["B8", "B4"]))
        .median()
    )
    vis = {"min": 0.0, "max": 0.9, "palette": ["#a50026", "#f9f7ae", "#006837"]}
    return img.getMapId(vis)["tile_fetcher"].url_format
```

- [ ] **Step 5:** En `main.py`, `POST /serie` y `GET /tiles/ndvi` con dependency + caché:

```python
import hashlib
import json as jsonlib
from collections.abc import Callable
from datetime import UTC, datetime

from monitor.geo import GeometriaInvalida, validar_poligono
from monitor.schemas import CampanaSerie, Punto, SerieRequest, SerieResponse

_cache: dict[str, dict] = {}

SIN_EE = "El cálculo en vivo no está disponible en este momento. Los lotes de la lista siguen funcionando."


def get_serie_fn() -> Callable:
    from monitor import ee_client  # local import: keeps `ee` out of test collection

    if not ee_client.is_configured():
        raise HTTPException(503, detail=SIN_EE)
    from monitor import ndvi

    return ndvi.serie_campana


@app.post("/serie")
def post_serie(req: SerieRequest, serie_fn: Annotated[Callable, Depends(get_serie_fn)]) -> SerieResponse:
    try:
        validar_poligono(req.geometria)
    except GeometriaInvalida as e:
        raise HTTPException(422, detail=str(e)) from e

    key = hashlib.sha256(
        (jsonlib.dumps(req.geometria, sort_keys=True) + ",".join(sorted(req.campanas))).encode()
    ).hexdigest()
    if key in _cache:
        return SerieResponse(**_cache[key])

    campanas = []
    for c in req.campanas:
        puntos_raw, borde = serie_fn(req.geometria, c)
        puntos = [Punto(**p) for p in puntos_raw]
        feno = analyze_campaign([p.fecha for p in puntos], [p.ndvi for p in puntos], c)
        campanas.append(CampanaSerie(campana=c, puntos=puntos, fenologia=feno,
                                     borde_no_recortado=borde))

    resp = SerieResponse(generado_en=datetime.now(UTC),
                         pipeline=PIPELINE_INFO, campanas=campanas)
    _cache[key] = resp.model_dump(mode="json")
    return resp
```

En los imports de `main.py` para este endpoint sumar `from monitor.pipeline_info import PIPELINE_INFO`. **Regla de imports:** `main.py` importa `pipeline_info`, nunca `ndvi` a nivel módulo — `ndvi` (que importa `ee`) solo se carga adentro de `get_serie_fn`/`get_tiles`, después de chequear credenciales. Así los tests nunca cargan `ee`.

`GET /tiles/ndvi` (con caché simple por parámetros, TTL no necesario para una jornada):

```python
_tiles_cache: dict[str, str] = {}


@app.get("/tiles/ndvi")
def get_tiles(campana: str, fecha: str) -> dict:
    from monitor import ee_client

    if not ee_client.is_configured():
        raise HTTPException(503, detail=SIN_EE)
    key = f"{campana}|{fecha}"
    if key not in _tiles_cache:
        from monitor import ndvi

        _tiles_cache[key] = ndvi.tiles_url(campana, fecha)
    return {"url": _tiles_cache[key]}
```

- [ ] **Step 6:** `uv run pytest` → PASS completo, sin red. `make lint`.
- [ ] **Step 7:** Verificación de la red de seguridad: `env -i PATH=$PATH uv run python -c "from monitor.main import app"` (sin `.env`) → importa sin error.
- [ ] **Step 8:** Commit: `feat: live NDVI pipeline behind injectable dependency, 503 without credentials`.

---

### Task 7: `scripts/precompute.py`

**Files:**
- Create: `scripts/precompute.py`
- Test: `tests/test_precompute.py`

**Interfaces:**
- Consumes: `lotes.load_lotes`, `analyze_campaign`, `pipeline_info.PIPELINE_INFO`, `ndvi.serie_campana` (inyectable).
- Produces: `precompute.run(data_dir: Path, serie_fn: Callable, desde: str = "2017/18") -> list[Path]` — escribe `data/series/{id}.json` con el esquema exacto de DATOS.md §1. `__main__` llama `run` con la función real.

- [ ] **Step 1:** Test que falla (usa el mismo `fake_serie` de Task 6, `tmp_path` con el geojson de fixtures copiado):

```python
import json
import shutil
from pathlib import Path

from scripts.precompute import campanas_desde, run

FIXTURES = Path(__file__).parent / "fixtures" / "data"


def fake_serie(geom, campana):
    return ([{"fecha": "2022-10-12", "ndvi": 0.61, "sd": 0.05, "pixeles": 900}], False)


def test_campanas_desde():
    assert campanas_desde("2017/18", hasta_year=2019) == ["2017/18", "2018/19", "2019/20"]


def test_run_writes_series_files(tmp_path):
    shutil.copy(FIXTURES / "lotes.geojson", tmp_path / "lotes.geojson")
    written = run(tmp_path, fake_serie, desde="2022/23", hasta_year=2022)
    assert written == [tmp_path / "series" / "test-lote-01.json"]
    doc = json.loads(written[0].read_text())
    assert doc["esquema"] == 1
    assert doc["pipeline"]["cs_umbral"] == 0.6
    assert doc["campanas"][0]["campana"] == "2022/23"
    assert "fenologia" in doc["campanas"][0]
```

- [ ] **Step 2:** Implementar:

```python
"""Regenerates data/series/ against Earth Engine. The only script that spends quota."""

import json
import sys
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from monitor.fenologia import analyze_campaign
from monitor.lotes import load_lotes
from monitor.pipeline_info import PIPELINE_INFO
from monitor.schemas import Punto

DATA_DIR = Path(__file__).resolve().parents[1] / "data"


def campanas_desde(desde: str, hasta_year: int | None = None) -> list[str]:
    if hasta_year is None:
        now = datetime.now(UTC)
        # current campaign starts July 1st
        hasta_year = now.year if now.month >= 7 else now.year - 1
    first = int(desde.split("/")[0])
    return [f"{y}/{str(y + 1)[2:]}" for y in range(first, hasta_year + 1)]


def run(data_dir: Path, serie_fn: Callable, desde: str = "2017/18",
        hasta_year: int | None = None) -> list[Path]:
    lotes = load_lotes(data_dir)["features"]
    out_dir = data_dir / "series"
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for feature in lotes:
        lote_id = feature["properties"]["id"]
        campanas = []
        for campana in campanas_desde(desde, hasta_year):
            puntos_raw, borde = serie_fn(feature["geometry"], campana)
            puntos = [Punto(**p) for p in puntos_raw]
            feno = analyze_campaign([p.fecha for p in puntos], [p.ndvi for p in puntos], campana)
            campanas.append({
                "campana": campana,
                "puntos": [p.model_dump(mode="json") for p in puntos],
                "fenologia": feno.model_dump(mode="json"),
                "borde_no_recortado": borde,
            })
        doc = {
            "esquema": 1, "lote_id": lote_id,
            "generado_en": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
            "pipeline": PIPELINE_INFO, "campanas": campanas,
        }
        path = out_dir / f"{lote_id}.json"
        path.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n")
        written.append(path)
        print(f"✓ {lote_id}: {len(campanas)} campañas")
    return written


if __name__ == "__main__":
    from monitor import ee_client

    if not ee_client.is_configured():
        sys.exit("Faltan credenciales de Earth Engine (.env). Ver README → Cómo correrlo.")
    from monitor.ndvi import serie_campana

    run(DATA_DIR, serie_campana)
```

- [ ] **Step 3:** `uv run pytest` → PASS. `make lint`. Commit: `feat: precompute script with injectable pipeline`.

---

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

### Task 9: Scaffold del frontend Next.js + copia de datos + tipos

**Files:**
- Create: `frontend/` (create-next-app), `frontend/scripts/copy-data.mjs`, `frontend/lib/types.ts`, `frontend/lib/campanas.ts`, `frontend/lib/api.ts`
- Modify: `frontend/package.json`, `frontend/app/layout.tsx`, `frontend/app/globals.css`

**Interfaces:**
- Produces (los usan Tasks 10-14):
  - Tipos TS: `Punto`, `Pico`, `Etiqueta`, `Fenologia`, `Campana`, `Serie`, `LoteProps`, `LoteFeature` (espejo exacto del JSON de DATOS.md §1)
  - `lib/campanas.ts`: `ETIQUETAS: Record<Etiqueta, string>`, `campanasDisponibles(serie: Serie): string[]`
  - `lib/api.ts`: `fetchLotes(): Promise<GeoJSON.FeatureCollection>` (de `/data/lotes.geojson`), `fetchSerie(id: string): Promise<Serie>` (de `/data/series/{id}.json`), `postSerie(geometria, campanas)` contra `NEXT_PUBLIC_API_URL`

- [ ] **Step 1:** Scaffold:

```bash
npx create-next-app@latest frontend --ts --tailwind --app --no-src-dir \
  --import-alias "@/*" --use-npm --eslint
cd frontend && npm i leaflet uplot && npm i -D @types/leaflet
```

- [ ] **Step 2:** `frontend/scripts/copy-data.mjs`:

```js
// Copies repo data into the build. The repo files are the single source of
// truth; public/data is a build artifact (gitignored).
import { cpSync, existsSync, mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";

const root = join(import.meta.dirname, "..", "..");
const out = join(import.meta.dirname, "..", "public", "data");
mkdirSync(join(out, "series"), { recursive: true });

const lotes = join(root, "data", "lotes.geojson");
if (existsSync(lotes)) {
  cpSync(lotes, join(out, "lotes.geojson"));
} else {
  // TODO: real geometries pending (drawn by Mateo). Never invent them.
  writeFileSync(join(out, "lotes.geojson"), JSON.stringify({ type: "FeatureCollection", features: [] }));
  console.warn("⚠ data/lotes.geojson no existe: se empaqueta una lista vacía");
}
const series = join(root, "data", "series");
if (existsSync(series)) cpSync(series, join(out, "series"), { recursive: true });
```

En `package.json`: `"predev": "node scripts/copy-data.mjs"`, `"prebuild": "node scripts/copy-data.mjs"`.

- [ ] **Step 3:** `frontend/lib/types.ts`:

```ts
export type Etiqueta = "cereal-invierno" | "cultivo-primera" | "cultivo-segunda";

export interface Punto { fecha: string; ndvi: number; sd: number; pixeles: number }
export interface Pico {
  fecha: string; ndvi: number; prominencia: number;
  etiqueta: Etiqueta; observaciones: number;
}
export interface Fenologia { picos: Pico[]; doble_cultivo: boolean }
export interface Campana {
  campana: string; puntos: Punto[]; fenologia: Fenologia;
  borde_no_recortado?: boolean;
}
export interface Serie {
  esquema: number; lote_id: string | null; generado_en: string;
  pipeline: Record<string, string | number>; campanas: Campana[];
}
export interface LoteProps {
  id: string; nombre: string; localidad: string; provincia: string;
  region: "sur-cordoba" | "zona-nucleo"; superficie_ha: number;
  cultivo_tipico: string; notas_demo: string;
}
```

`frontend/lib/campanas.ts`:

```ts
import type { Etiqueta, Serie } from "./types";

// User-facing copy: always "probable", never certainty (honestidad del método)
export const ETIQUETAS: Record<Etiqueta, string> = {
  "cereal-invierno": "Probable trigo o cebada",
  "cultivo-primera": "Cultivo de primera",
  "cultivo-segunda": "Probable soja de segunda o maíz tardío",
};

export function campanasDisponibles(serie: Serie): string[] {
  return serie.campanas.map((c) => c.campana);
}
```

`frontend/lib/api.ts`:

```ts
import type { Serie } from "./types";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";

export async function fetchLotes(): Promise<GeoJSON.FeatureCollection> {
  const r = await fetch("/data/lotes.geojson");
  return r.json();
}

export async function fetchSerie(id: string): Promise<Serie> {
  const r = await fetch(`/data/series/${id}.json`);
  if (!r.ok) throw new Error(`No encontramos la serie del lote ${id}`);
  return r.json();
}

export async function postSerie(
  geometria: GeoJSON.Polygon, campanas: string[],
): Promise<Serie> {
  if (!API) throw new Error("El cálculo en vivo no está configurado.");
  const r = await fetch(`${API}/serie`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ geometria, campanas }),
  });
  if (!r.ok) {
    const body = await r.json().catch(() => null);
    throw new Error(body?.detail ?? "No pudimos calcular la serie. Probá de nuevo.");
  }
  return r.json();
}
```

- [ ] **Step 4:** `layout.tsx`: `<html lang="es">`, metadata `title: "Monitor NDVI de Lotes"`, description es-AR. Purga de la home de ejemplo de create-next-app.
- [ ] **Step 5:** `npm run build` → OK con warning de lista vacía. `npm run lint` limpio.
- [ ] **Step 6:** Commit: `feat: nextjs scaffold, data bundling and typed contract`.

---

### Task 10: Gráfico de serie con uPlot (banda de desvío + picos anotados)

**Files:**
- Create: `frontend/components/SerieChart.tsx`
- Modify: `frontend/app/page.tsx`

**Interfaces:**
- Consumes: tipos de Task 9.
- Produces: `<SerieChart campanas={Campana[]} />` — client component. Con 1 campaña: línea NDVI + banda `ndvi±sd` + marcadores de picos con su etiqueta de `ETIQUETAS`. Con 2: dos líneas superpuestas sobre eje "día de campaña" (0–365 desde el 1 jul), sin banda. Eje Y rotulado **"verde del lote"** con "NDVI" en subtítulo chico (SPEC §1).

- [ ] **Step 1:** `SerieChart.tsx` (client, uPlot directo — sin wrapper de terceros):

```tsx
"use client";

import { useEffect, useRef } from "react";
import uPlot from "uplot";
import "uplot/dist/uPlot.min.css";
import { ETIQUETAS } from "@/lib/campanas";
import type { Campana } from "@/lib/types";

function diaDeCampana(fecha: string, campana: string): number {
  const start = Date.UTC(parseInt(campana.slice(0, 4)), 6, 1); // July 1st
  return (Date.parse(fecha) - start) / 86_400_000;
}

const COLORES = ["#15803d", "#b45309"]; // green: selected, amber: comparison

export default function SerieChart({ campanas }: { campanas: Campana[] }) {
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!ref.current || campanas.length === 0) return;
    const x = campanas[0].puntos.map((p) => diaDeCampana(p.fecha, campanas[0].campana));
    const data: uPlot.AlignedData = [
      x,
      campanas[0].puntos.map((p) => p.ndvi),
      ...(campanas.length === 1
        ? [
            campanas[0].puntos.map((p) => p.ndvi + p.sd),
            campanas[0].puntos.map((p) => Math.max(0, p.ndvi - p.sd)),
          ]
        : []),
    ];
    // second campaign gets its own x, aligned by día de campaña via join
    let joined = data;
    let series2: uPlot.Series[] = [];
    if (campanas[1]) {
      const x2 = campanas[1].puntos.map((p) => diaDeCampana(p.fecha, campanas[1].campana));
      joined = uPlot.join([
        [x, data[1] as number[]],
        [x2, campanas[1].puntos.map((p) => p.ndvi)],
      ]) as uPlot.AlignedData;
      series2 = [{ label: campanas[1].campana, stroke: COLORES[1], width: 2 }];
    }

    const bands: uPlot.Band[] =
      campanas.length === 1 ? [{ series: [2, 3], fill: "rgba(21,128,61,0.12)" }] : [];

    const plot = new uPlot(
      {
        width: ref.current.clientWidth,
        height: 280,
        padding: [12, 8, 0, 0],
        bands,
        scales: { x: { time: false }, y: { range: [0, 1] } },
        axes: [
          {
            label: "campaña (jul → jun)",
            values: (_u, ticks) =>
              ticks.map((d) => {
                const meses = ["jul", "ago", "sep", "oct", "nov", "dic", "ene", "feb", "mar", "abr", "may", "jun"];
                return meses[Math.floor(d / 30.4) % 12] ?? "";
              }),
          },
          { label: "verde del lote (NDVI)" },
        ],
        series: [
          {},
          { label: campanas[0].campana, stroke: COLORES[0], width: 2 },
          ...(campanas.length === 1
            ? [
                { show: true, stroke: "transparent" },
                { show: true, stroke: "transparent" },
              ]
            : series2),
        ],
        hooks: {
          drawClear: [
            (u) => {
              // annotate detected peaks: honest label, "probable", never species certainty
              const ctx = u.ctx;
              for (const pico of campanas[0].fenologia.picos) {
                const dx = diaDeCampana(pico.fecha, campanas[0].campana);
                const cx = u.valToPos(dx, "x", true);
                const cy = u.valToPos(pico.ndvi, "y", true);
                ctx.save();
                ctx.fillStyle = "#166534";
                ctx.beginPath();
                ctx.arc(cx, cy, 5, 0, Math.PI * 2);
                ctx.fill();
                ctx.font = "12px system-ui";
                ctx.fillText(ETIQUETAS[pico.etiqueta], cx + 8, cy - 8);
                ctx.restore();
              }
            },
          ],
        },
      },
      joined,
      ref.current,
    );
    return () => plot.destroy();
  }, [campanas]);

  if (campanas.length === 0) return null;
  return <div ref={ref} className="w-full" role="img" aria-label="Curva de verde del lote por campaña" />;
}
```

- [ ] **Step 2:** En `app/page.tsx` (client component por ahora), estado mínimo: carga `fetchLotes()`, si está vacío muestra el estado TODO:

```tsx
"use client";

import dynamic from "next/dynamic";
import { useEffect, useState } from "react";
import { fetchLotes, fetchSerie } from "@/lib/api";
import type { LoteProps, Serie } from "@/lib/types";

const SerieChart = dynamic(() => import("@/components/SerieChart"), { ssr: false });

export default function Home() {
  const [lotes, setLotes] = useState<GeoJSON.Feature[]>([]);
  const [serie, setSerie] = useState<Serie | null>(null);
  const [campana, setCampana] = useState<string>("");

  useEffect(() => {
    fetchLotes().then((fc) => setLotes(fc.features));
  }, []);

  async function elegirLote(id: string) {
    const s = await fetchSerie(id);
    setSerie(s);
    setCampana(s.campanas.at(-1)?.campana ?? "");
  }

  const seleccionada = serie?.campanas.filter((c) => c.campana === campana) ?? [];

  return (
    <main className="mx-auto max-w-3xl p-4 space-y-4">
      <h1 className="text-xl font-bold">Monitor NDVI de Lotes</h1>
      {lotes.length === 0 ? (
        <p className="text-neutral-600">
          Todavía no hay lotes de referencia cargados. {/* TODO: geometrías reales de Mateo */}
        </p>
      ) : (
        <div className="flex flex-wrap gap-2">
          <select
            aria-label="Elegí un lote"
            className="rounded border p-2"
            onChange={(e) => e.target.value && elegirLote(e.target.value)}
            defaultValue=""
          >
            <option value="" disabled>Elegí un lote</option>
            {lotes.map((f) => {
              const p = f.properties as unknown as LoteProps;
              return <option key={p.id} value={p.id}>{p.nombre} — {p.localidad}</option>;
            })}
          </select>
          {serie && (
            <select
              aria-label="Elegí una campaña"
              className="rounded border p-2"
              value={campana}
              onChange={(e) => setCampana(e.target.value)}
            >
              {serie.campanas.map((c) => <option key={c.campana}>{c.campana}</option>)}
            </select>
          )}
        </div>
      )}
      {seleccionada.length > 0 && <SerieChart campanas={seleccionada} />}
      {seleccionada[0]?.fenologia.doble_cultivo && (
        <p className="text-sm text-green-800">
          Esta campaña muestra el patrón de doble cultivo: dos picos en la misma campaña.
        </p>
      )}
    </main>
  );
}
```

- [ ] **Step 3:** Verificar con datos: copiar temporalmente `tests/fixtures/data/` a `data/` **NO** — en cambio, correr `npm run dev` y probar con `frontend/public/data/` poblado a mano desde los fixtures del backend (`cp -r tests/fixtures/data/* frontend/public/data/`), que no toca `data/` del repo. La curva se ve, el selector anda. Borrar la copia manual después (el `predev` la pisa igual).
- [ ] **Step 4:** `npm run build && npm run lint` → OK. Commit: `feat: serie chart with sd band and peak annotations`.

---

### Task 11: Mapa Leaflet con lotes y basemap satelital

**Files:**
- Create: `frontend/components/LoteMap.tsx`
- Modify: `frontend/app/page.tsx`

**Interfaces:**
- Consumes: `fetchLotes` (Task 9).
- Produces: `<LoteMap lotes={GeoJSON.Feature[]} seleccionado={string | null} onSelect={(id: string) => void} />` — client component con `dynamic import` (`ssr: false`). Basemap Esri World Imagery con atribución visible + leyenda Copernicus (DATOS.md §3). Centro inicial: Río Cuarto `[-33.13, -64.35]`, zoom 11.

- [ ] **Step 1:** `LoteMap.tsx`:

```tsx
"use client";

import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { useEffect, useRef } from "react";

const RIO_CUARTO: L.LatLngExpression = [-33.13, -64.35];

export default function LoteMap({
  lotes, seleccionado, onSelect,
}: {
  lotes: GeoJSON.Feature[];
  seleccionado: string | null;
  onSelect: (id: string) => void;
}) {
  const div = useRef<HTMLDivElement>(null);
  const map = useRef<L.Map | null>(null);
  const layer = useRef<L.GeoJSON | null>(null);

  useEffect(() => {
    if (!div.current || map.current) return;
    map.current = L.map(div.current, { attributionControl: true }).setView(RIO_CUARTO, 11);
    L.tileLayer(
      "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
      {
        maxZoom: 17,
        // TODO: verificar términos del proveedor antes de publicar (DATOS.md §3)
        attribution:
          "Imágenes © Esri · Contiene datos Copernicus Sentinel modificados (2017-2026)",
      },
    ).addTo(map.current);
    return () => { map.current?.remove(); map.current = null; };
  }, []);

  useEffect(() => {
    if (!map.current) return;
    layer.current?.remove();
    layer.current = L.geoJSON({ type: "FeatureCollection", features: lotes } as GeoJSON.FeatureCollection, {
      style: (f) => ({
        color: f?.properties?.id === seleccionado ? "#facc15" : "#22c55e",
        weight: 2,
        fillOpacity: 0.1,
      }),
      onEachFeature: (f, l) => l.on("click", () => onSelect(f.properties.id)),
    }).addTo(map.current);
    if (lotes.length > 0 && !seleccionado) {
      map.current.fitBounds(layer.current.getBounds(), { padding: [20, 20] });
    }
  }, [lotes, seleccionado, onSelect]);

  return <div ref={div} className="h-64 w-full rounded md:h-80" aria-label="Mapa de lotes de referencia" />;
}
```

- [ ] **Step 2:** En `page.tsx`: `const LoteMap = dynamic(() => import("@/components/LoteMap"), { ssr: false })`, renderizarlo arriba del selector, pasar `seleccionado` (estado nuevo `loteId`) y `onSelect={elegirLote}` (que ahora también setea `loteId`). Orden de pantalla según SPEC §6: mapa → selectores → gráfico.
- [ ] **Step 3:** Prueba manual con datos de fixtures (mismo procedimiento de Task 10 Step 3): el lote aparece sobre el satelital, tocarlo carga la curva, el seleccionado se pinta amarillo.
- [ ] **Step 4:** `npm run build && npm run lint` → OK. Commit: `feat: leaflet map with satellite basemap and lot selection`.

---

### Task 12: Comparación de campañas

**Files:**
- Modify: `frontend/app/page.tsx`

**Interfaces:**
- Consumes: `SerieChart` ya acepta `campanas: Campana[]` con 2 elementos (Task 10).
- Produces: botón "Comparar campañas" que muestra un segundo `<select>`; al elegir, `SerieChart` recibe `[seleccionada, comparada]` superpuestas (misma escala "día de campaña"). Botón "Dejar de comparar" vuelve a una. La 22/23 contra una normal es la comparación que más habla (README) — el segundo select defaultea a "2022/23" si existe y no es la seleccionada.

- [ ] **Step 1:** Estado `compararCon: string | null`. UI:

```tsx
{serie && !compararCon && (
  <button
    className="rounded border px-3 py-2 text-sm"
    onClick={() => {
      const otra = serie.campanas.find((c) => c.campana === "2022/23" && c.campana !== campana)
        ?? serie.campanas.find((c) => c.campana !== campana);
      if (otra) setCompararCon(otra.campana);
    }}
  >
    Comparar campañas
  </button>
)}
{compararCon && (
  <div className="flex items-center gap-2">
    <select aria-label="Campaña a comparar" className="rounded border p-2" value={compararCon}
      onChange={(e) => setCompararCon(e.target.value)}>
      {serie!.campanas.filter((c) => c.campana !== campana)
        .map((c) => <option key={c.campana}>{c.campana}</option>)}
    </select>
    <button className="text-sm underline" onClick={() => setCompararCon(null)}>
      Dejar de comparar
    </button>
  </div>
)}
```

y el dato al gráfico: `const paraGrafico = [...seleccionada, ...(compararCon ? serie!.campanas.filter(c => c.campana === compararCon) : [])]`.

- [ ] **Step 2:** Al cambiar de lote o de campaña principal, resetear `compararCon` a `null` (evita comparar campañas de lotes distintos).
- [ ] **Step 3:** Prueba manual: 2022/23 contra 2023/24 superpuestas, una sola escala, leyenda con ambas campañas. `npm run build` OK. Commit: `feat: campaign comparison overlay`.

---

### Task 13: Dibujo en vivo contra la API

**Files:**
- Create: `frontend/components/DrawTool.tsx`
- Modify: `frontend/components/LoteMap.tsx`, `frontend/app/page.tsx`
- `npm i leaflet-draw && npm i -D @types/leaflet-draw`

**Interfaces:**
- Consumes: `postSerie` (Task 9), mapa de Task 11.
- Produces: botón "Dibujar mi lote" que carga `DrawTool` por `dynamic import` **recién al tocarlo** (SPEC §6: bajo demanda). Al cerrar el polígono: `postSerie(geom, [campanaActual])`, spinner con texto "Calculando contra el satélite… puede tardar unos segundos", errores 422/503 mostrados tal cual (`detail` viene en español del backend).

- [ ] **Step 1:** `DrawTool.tsx`:

```tsx
"use client";

import L from "leaflet";
import "leaflet-draw";
import "leaflet-draw/dist/leaflet.draw.css";
import { useEffect } from "react";

export default function DrawTool({
  map, onPolygon,
}: { map: L.Map; onPolygon: (geom: GeoJSON.Polygon) => void }) {
  useEffect(() => {
    const drawn = new L.FeatureGroup().addTo(map);
    const control = new L.Control.Draw({
      draw: {
        polygon: { allowIntersection: false, showArea: true },
        marker: false, circle: false, circlemarker: false, polyline: false, rectangle: false,
      },
      edit: { featureGroup: drawn },
    });
    map.addControl(control);
    const handler = (e: L.LeafletEvent) => {
      const layer = (e as L.DrawEvents.Created).layer as L.Polygon;
      drawn.addLayer(layer);
      onPolygon(layer.toGeoJSON().geometry as GeoJSON.Polygon);
    };
    map.on(L.Draw.Event.CREATED, handler);
    return () => {
      map.off(L.Draw.Event.CREATED, handler);
      map.removeControl(control);
      drawn.remove();
    };
  }, [map, onPolygon]);
  return null;
}
```

- [ ] **Step 2:** `LoteMap` expone el mapa: prop opcional `onMapReady?: (m: L.Map) => void`, llamada tras crear. `page.tsx`: estado `dibujando: boolean`, `mapa: L.Map | null`; el botón "Dibujar mi lote" setea `dibujando=true` y monta `const DrawTool = dynamic(() => import("@/components/DrawTool"), { ssr: false })` solo si `dibujando`. `onPolygon` llama `postSerie` con `try/catch`, estados `cargando` / `error: string | null`; el resultado se setea como `serie` (con `lote_id: null` el título muestra "Tu lote").
- [ ] **Step 3:** Prueba manual de punta a punta con el backend levantado **sin credenciales**: dibujar → error 503 con el mensaje "El cálculo en vivo no está disponible…" visible en la UI. (La prueba con EE real queda para cuando existan credenciales — TODO bloqueante de Mateo.)
- [ ] **Step 4:** `npm run build && npm run lint` → OK. Verificar en el output del build que `leaflet-draw` NO está en el chunk inicial (aparece como chunk aparte). Commit: `feat: on-demand draw tool wired to live API`.

---

### Task 14: Pulido — copy es-AR, accesibilidad, presupuesto de peso

**Files:**
- Modify: `frontend/app/page.tsx`, `frontend/app/layout.tsx`, `frontend/app/globals.css`

- [ ] **Step 1:** Pasada de copy contra `docs/DOMINIO.md → Cómo hablar de esto`: voseo en todos los strings ("Elegí", "Dibujá", "Probá de nuevo"), eje "verde del lote", nunca "es trigo" — siempre "probable". Pie de página con la atribución obligatoria: "Contiene datos Copernicus Sentinel modificados (2017-2026)" + nota "La anotación de doble cultivo es una heurística sobre la forma de la curva, no un clasificador."
- [ ] **Step 2:** Accesibilidad base (README §requisitos): foco visible (`focus-visible:ring-2` en botones/selects), contraste AA (verificar el verde `#15803d` sobre blanco = 4.7:1 ✓), `@media (prefers-reduced-motion: reduce)` en `globals.css` desactivando transiciones.
- [ ] **Step 3:** Presupuesto: `npm run build` y sumar "First Load JS" de la ruta `/` + CSS + `lotes.geojson`. Debe dar **< 500 KB transferidos** (gz). Si se pasa: revisar que Leaflet/uPlot/draw estén en chunks lazy y que no se importe nada de más. Registrar el número real en el commit message.
- [ ] **Step 4:** Verificación en viewport 390 px con throttling Slow 4G (DevTools): LCP < 2.5 s con la lista precomputada. Documentar el valor medido.
- [ ] **Step 5:** Commit: `polish: rioplatense copy, a11y, weight budget verified at NNN KB`.

---

## Verificación final (definición de "hecho" de CLAUDE.md)

- [ ] `make test` pasa — ningún test necesita red ni credenciales
- [ ] `make lint` limpio; `npm run lint` y `npm run build` en `frontend/` limpios
- [ ] `env -i PATH=$PATH uv run python -c "from monitor.main import app"` importa sin `.env`
- [ ] Frontend levanta con `data/` vacío (estado TODO visible, sin crash)
- [ ] Todo string visible en español rioplatense con voseo
- [ ] TODOs bloqueantes explícitos: `data/lotes.geojson` real, credenciales GCP, verificación de términos del basemap

## Fuera de alcance de este plan (queda para cuando existan los inputs de Mateo)

- `make precompute` real contra Earth Engine (necesita credenciales + lotes reales)
- Deploy a Cloud Run y Vercel (INFRA.md §3-4) — la infra existe como Dockerfile y config
- Capa de tiles NDVI en el mapa (endpoint listo; la integración visual es un extra post-corte 1)
