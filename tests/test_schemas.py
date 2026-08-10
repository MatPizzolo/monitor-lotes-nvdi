from datetime import date

import pytest
from pydantic import ValidationError

from monitor.schemas import Pico, SerieRequest

POLY = {
    "type": "Polygon",
    "coordinates": [[[-64.3, -33.1], [-64.3, -33.12], [-64.28, -33.12], [-64.3, -33.1]]],
}


def test_serie_request_accepts_valid_campana():
    r = SerieRequest(geometria=POLY, campanas=["2022/23"])
    assert r.campanas == ["2022/23"]


@pytest.mark.parametrize("bad", ["2022", "22/23", "2022/24", "2022-23"])
def test_serie_request_rejects_malformed_campana(bad):
    with pytest.raises(ValidationError):
        SerieRequest(geometria=POLY, campanas=[bad])


def test_serie_request_rejects_empty_campanas():
    with pytest.raises(ValidationError):
        SerieRequest(geometria=POLY, campanas=[])


def test_serie_request_rejects_too_many_campanas():
    # 13 valid, distinct campañas — one more than the max_length=12 cap.
    campanas = [f"{y}/{str(y + 1)[2:]}" for y in range(2010, 2023)]
    assert len(campanas) == 13
    with pytest.raises(ValidationError):
        SerieRequest(geometria=POLY, campanas=campanas)


def test_pico_rounds_ndvi_to_3_decimals():
    p = Pico(
        fecha=date(2022, 10, 5),
        ndvi=0.75349,
        prominencia=0.31111,
        etiqueta="cereal-invierno",
        observaciones=9,
    )
    assert p.ndvi == 0.753
