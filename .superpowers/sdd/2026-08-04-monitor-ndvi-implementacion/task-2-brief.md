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

