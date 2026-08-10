import json
import shutil
from pathlib import Path

from scripts.precompute import campanas_desde, run

FIXTURES = Path(__file__).parent / "fixtures" / "data"


def fake_serie(geom, campana):
    return ([{"fecha": "2022-10-12", "ndvi": 0.61, "sd": 0.05, "pixeles": 900}], False)


def test_campanas_desde():
    assert campanas_desde("2017/18", hasta_year=2019) == ["2017/18", "2018/19", "2019/20"]


def test_run_writes_series_files(tmp_path):
    shutil.copy(FIXTURES / "lotes.geojson", tmp_path / "lotes.geojson")
    written = run(tmp_path, fake_serie, desde="2022/23", hasta_year=2022)
    assert written == [tmp_path / "series" / "test-lote-01.json"]
    doc = json.loads(written[0].read_text())
    assert doc["esquema"] == 2
    assert doc["pipeline"]["cs_umbral"] == 0.6
    assert doc["campanas"][0]["campana"] == "2022/23"
    assert "fenologia" in doc["campanas"][0]


def test_run_incluye_relato(tmp_path):
    shutil.copytree(FIXTURES, tmp_path, dirs_exist_ok=True)
    run(tmp_path, fake_serie, desde="2022/23", hasta_year=2023)
    doc = json.loads(next((tmp_path / "series").glob("*.json")).read_text())
    assert doc["esquema"] == 2
    assert all(isinstance(c["relato"], str) for c in doc["campanas"])
    assert doc["campanas"][0]["comparativa"] is None  # la primera no tiene contra qué
