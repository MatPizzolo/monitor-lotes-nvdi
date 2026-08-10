"""Shared fixtures for pipeline tests: deterministic synthetic NDVI series.

No network, no Earth Engine — every series here is generated in-process so
these fixtures can back tests that must never touch a real satellite.
"""

from datetime import date, timedelta

import numpy as np
import pytest


def _gauss_series(
    start: date, end: date, bumps: list[tuple[date, float, int]], base: float = 0.2, step: int = 10
) -> tuple[list[date], list[float]]:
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
    return _gauss_series(
        date(2022, 7, 4),
        date(2023, 6, 25),
        [(date(2022, 10, 10), 0.55, 25), (date(2023, 3, 10), 0.5, 30)],
    )


@pytest.fixture
def serie_un_pico():
    """Soja de primera, pico ~15 ene. Campaña 2022/23."""
    return _gauss_series(date(2022, 7, 4), date(2023, 6, 25), [(date(2023, 1, 15), 0.65, 35)])


@pytest.fixture
def serie_sequia():
    """Campaña aplastada: nunca supera 0.45."""
    return _gauss_series(
        date(2022, 7, 4), date(2023, 6, 25), [(date(2023, 1, 15), 0.2, 35)], base=0.18
    )
