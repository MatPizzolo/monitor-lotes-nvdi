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

