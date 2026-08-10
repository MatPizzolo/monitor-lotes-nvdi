"""Geometry validation for user-drawn polygons. No Earth Engine here:
every check runs before spending EE quota (SPEC §2)."""

from itertools import pairwise
from math import radians, sin

EARTH_R = 6_371_008.8  # mean Earth radius, meters
ARG_LAT = (-55.1, -21.7)
ARG_LON = (-73.6, -53.6)
MIN_HA, MAX_HA = 1.0, 2000.0
MAX_VERTICES = 500  # rejected before the O(n²) self-intersection check (SPEC §2)


class GeometriaInvalida(ValueError):
    """Message is user-facing Spanish; the API returns it verbatim in a 422."""


def _ring(geom: dict) -> list[list[float]]:
    if geom.get("type") != "Polygon" or not geom.get("coordinates"):
        raise GeometriaInvalida("La geometría tiene que ser un polígono.")
    return geom["coordinates"][0]


def superficie_ha(geom: dict) -> float:
    ring = _ring(geom)
    area = 0.0
    for (lon1, lat1), (lon2, lat2) in pairwise(ring):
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
    if len(ring) - 1 > MAX_VERTICES:
        raise GeometriaInvalida(
            f"El polígono tiene demasiados vértices: el máximo es {MAX_VERTICES}."
        )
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
