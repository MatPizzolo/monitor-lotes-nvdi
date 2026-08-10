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

