"""Phenology heuristics over an NDVI series shape.

This is NOT a trained classifier. Peaks are detected on the smoothed curve
and labeled by their calendar window inside the campaign (SPEC §4).
"""

from datetime import date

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
    if len(fechas) >= 2:
        # Sort a paired copy: callers (e.g. POST /fenologia) may send points
        # out of order, and np.interp downstream requires xs increasing.
        fechas, ndvi = (list(t) for t in zip(*sorted(zip(fechas, ndvi))))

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
