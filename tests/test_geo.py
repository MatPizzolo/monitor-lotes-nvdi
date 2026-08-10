import pytest

from monitor.geo import GeometriaInvalida, superficie_ha, validar_poligono

# ~100 ha square near Río Cuarto (0.01° ≈ 1.1 km at this latitude for lat; lon scaled)
SQUARE = {
    "type": "Polygon",
    "coordinates": [
        [
            [-64.35, -33.10],
            [-64.35, -33.109],
            [-64.339, -33.109],
            [-64.339, -33.10],
            [-64.35, -33.10],
        ]
    ],
}


def test_superficie_reasonable():
    assert 80 < superficie_ha(SQUARE) < 130


def test_valid_polygon_passes():
    validar_poligono(SQUARE)


def test_open_ring_rejected():
    bad = {
        "type": "Polygon",
        "coordinates": [[[-64.3, -33.1], [-64.3, -33.11], [-64.29, -33.11]]],
    }
    with pytest.raises(GeometriaInvalida, match="cerrado"):
        validar_poligono(bad)


def test_too_small_rejected():
    tiny = {
        "type": "Polygon",
        "coordinates": [
            [
                [-64.3, -33.1],
                [-64.3, -33.1003],
                [-64.2997, -33.1003],
                [-64.3, -33.1],
            ]
        ],
    }
    with pytest.raises(GeometriaInvalida, match="1 ha"):
        validar_poligono(tiny)


def test_outside_argentina_rejected():
    paris = {
        "type": "Polygon",
        "coordinates": [
            [
                [2.3, 48.85],
                [2.3, 48.86],
                [2.31, 48.86],
                [2.3, 48.85],
            ]
        ],
    }
    with pytest.raises(GeometriaInvalida, match="Argentina"):
        validar_poligono(paris)


def test_too_many_vertices_rejected():
    # 501 distinct vertices (+ closing point) — must be rejected before the
    # O(n²) self-intersection check even though this ring is otherwise simple.
    n = 501
    ring = [[-64.3 + 0.0001 * i, -33.1] for i in range(n)]
    ring.append(ring[0])
    poly = {"type": "Polygon", "coordinates": [ring]}
    with pytest.raises(GeometriaInvalida, match="vértices"):
        validar_poligono(poly)


def test_self_intersection_rejected():
    bowtie = {
        "type": "Polygon",
        "coordinates": [
            [
                [-64.35, -33.10],
                [-64.30, -33.15],
                [-64.30, -33.10],
                [-64.35, -33.15],
                [-64.35, -33.10],
            ]
        ],
    }
    with pytest.raises(GeometriaInvalida, match="simple"):
        validar_poligono(bowtie)
