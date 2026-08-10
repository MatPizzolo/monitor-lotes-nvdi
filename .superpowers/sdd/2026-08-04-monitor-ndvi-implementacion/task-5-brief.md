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

