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
    body = {
        "campana": "2022/23",
        "puntos": [{"fecha": f.isoformat(), "ndvi": v} for f, v in zip(fechas, ndvi)],
    }
    r = client.post("/fenologia", json=body)
    assert r.status_code == 200
    assert r.json()["doble_cultivo"] is True
