import pytest
from fastapi.testclient import TestClient

from monitor import main
from monitor.main import app, get_serie_fn

POLY = {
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


def fake_serie(geom, campana):
    return ([{"fecha": "2022-10-12", "ndvi": 0.61, "sd": 0.05, "pixeles": 900}], False)


@pytest.fixture(autouse=True)
def _clear_cache():
    # `_cache` / `_tiles_cache` are module-level (deliberately, so they survive
    # across requests in the running app). Tests must not leak entries into
    # each other though.
    main._cache.clear()
    main._tiles_cache.clear()
    yield


@pytest.fixture
def client():
    app.dependency_overrides[get_serie_fn] = lambda: fake_serie
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def sin_credenciales(monkeypatch):
    # Forces the "not configured" path regardless of a real .env in the repo
    # root (which may carry real GEE credentials for local/deploy use) — these
    # two tests assert the offline-safe 503 behavior and must not depend on
    # ambient environment state (CLAUDE.md: "ningún test toca la red").
    from monitor.settings import settings

    monkeypatch.setattr(settings, "gee_service_account", "")
    monkeypatch.setattr(settings, "gee_key_path", "")
    monkeypatch.setattr(settings, "gee_project", "")


def test_serie_viva_happy_path(client):
    r = client.post("/serie", json={"geometria": POLY, "campanas": ["2022/23"]})
    assert r.status_code == 200
    body = r.json()
    assert body["campanas"][0]["campana"] == "2022/23"
    assert body["campanas"][0]["puntos"][0]["ndvi"] == 0.61
    assert "fenologia" in body["campanas"][0]


def test_serie_viva_validates_before_computing(client):
    open_ring = {
        "type": "Polygon",
        "coordinates": [[[-64.3, -33.1], [-64.3, -33.11], [-64.29, -33.11]]],
    }
    r = client.post("/serie", json={"geometria": open_ring, "campanas": ["2022/23"]})
    assert r.status_code == 422
    assert "cerrado" in r.json()["detail"]


def test_serie_viva_503_without_credentials(sin_credenciales):
    # No override: real dependency, forced-unconfigured settings
    r = TestClient(app).post("/serie", json={"geometria": POLY, "campanas": ["2022/23"]})
    assert r.status_code == 503
    assert "lista" in r.json()["detail"]  # message points to the precomputed list


def test_serie_viva_uses_cache(client):
    calls = []

    def counting(geom, campana):
        calls.append(campana)
        return fake_serie(geom, campana)

    app.dependency_overrides[get_serie_fn] = lambda: counting
    c = TestClient(app)
    c.post("/serie", json={"geometria": POLY, "campanas": ["2022/23"]})
    c.post("/serie", json={"geometria": POLY, "campanas": ["2022/23"]})
    assert len(calls) == 1


def test_tiles_503_without_credentials(sin_credenciales):
    # No override: real dependency, forced-unconfigured settings
    r = TestClient(app).get("/tiles/ndvi", params={"campana": "2022/23", "fecha": "2022-10-12"})
    assert r.status_code == 503
    assert "lista" in r.json()["detail"]  # message points to the precomputed list


def test_tiles_rejects_invalid_campana():
    # Regardless of ambient credential state, validation runs first and must
    # win: 422, never 503 (get_tiles validates before checking is_configured).
    r = TestClient(app).get("/tiles/ndvi", params={"campana": "2022", "fecha": "2022-10-12"})
    assert r.status_code == 422
    assert "Campaña inválida" in r.json()["detail"]


def test_tiles_rejects_invalid_fecha():
    r = TestClient(app).get("/tiles/ndvi", params={"campana": "2022/23", "fecha": "not-a-date"})
    assert r.status_code == 422
    assert "Fecha inválida" in r.json()["detail"]


def test_serie_viva_orden_cronologico(client):
    # Campaigns come back sorted chronologically regardless of the order they
    # were requested in ("YYYY/YY" sorts lexicographically == chronologically).
    r = client.post("/serie", json={"geometria": POLY, "campanas": ["2023/24", "2022/23"]})
    assert r.status_code == 200
    body = r.json()
    assert [c["campana"] for c in body["campanas"]] == ["2022/23", "2023/24"]


def test_serie_viva_incluye_relato(client):
    r = client.post("/serie", json={"geometria": POLY, "campanas": ["2022/23"]})
    body = r.json()
    assert body["esquema"] == 2
    # fake_serie da un solo punto: sin picos, pero el relato existe igual
    assert (
        body["campanas"][0]["relato"] == "No se detectó un ciclo de cultivo claro en esta campaña."
    )
    assert body["campanas"][0]["comparativa"] is None  # primera campaña pedida
