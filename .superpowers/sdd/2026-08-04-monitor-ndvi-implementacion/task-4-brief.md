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

