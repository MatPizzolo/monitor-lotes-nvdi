### Task 7: `scripts/precompute.py`

**Files:**
- Create: `scripts/precompute.py`
- Test: `tests/test_precompute.py`

**Interfaces:**
- Consumes: `lotes.load_lotes`, `analyze_campaign`, `pipeline_info.PIPELINE_INFO`, `ndvi.serie_campana` (inyectable).
- Produces: `precompute.run(data_dir: Path, serie_fn: Callable, desde: str = "2017/18") -> list[Path]` — escribe `data/series/{id}.json` con el esquema exacto de DATOS.md §1. `__main__` llama `run` con la función real.

- [ ] **Step 1:** Test que falla (usa el mismo `fake_serie` de Task 6, `tmp_path` con el geojson de fixtures copiado):

```python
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
    assert doc["esquema"] == 1
    assert doc["pipeline"]["cs_umbral"] == 0.6
    assert doc["campanas"][0]["campana"] == "2022/23"
    assert "fenologia" in doc["campanas"][0]
```

- [ ] **Step 2:** Implementar:

```python
"""Regenerates data/series/ against Earth Engine. The only script that spends quota."""

import json
import sys
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from monitor.fenologia import analyze_campaign
from monitor.lotes import load_lotes
from monitor.pipeline_info import PIPELINE_INFO
from monitor.schemas import Punto

DATA_DIR = Path(__file__).resolve().parents[1] / "data"


def campanas_desde(desde: str, hasta_year: int | None = None) -> list[str]:
    if hasta_year is None:
        now = datetime.now(UTC)
        # current campaign starts July 1st
        hasta_year = now.year if now.month >= 7 else now.year - 1
    first = int(desde.split("/")[0])
    return [f"{y}/{str(y + 1)[2:]}" for y in range(first, hasta_year + 1)]


def run(data_dir: Path, serie_fn: Callable, desde: str = "2017/18",
        hasta_year: int | None = None) -> list[Path]:
    lotes = load_lotes(data_dir)["features"]
    out_dir = data_dir / "series"
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for feature in lotes:
        lote_id = feature["properties"]["id"]
        campanas = []
        for campana in campanas_desde(desde, hasta_year):
            puntos_raw, borde = serie_fn(feature["geometry"], campana)
            puntos = [Punto(**p) for p in puntos_raw]
            feno = analyze_campaign([p.fecha for p in puntos], [p.ndvi for p in puntos], campana)
            campanas.append({
                "campana": campana,
                "puntos": [p.model_dump(mode="json") for p in puntos],
                "fenologia": feno.model_dump(mode="json"),
                "borde_no_recortado": borde,
            })
        doc = {
            "esquema": 1, "lote_id": lote_id,
            "generado_en": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
            "pipeline": PIPELINE_INFO, "campanas": campanas,
        }
        path = out_dir / f"{lote_id}.json"
        path.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n")
        written.append(path)
        print(f"✓ {lote_id}: {len(campanas)} campañas")
    return written


if __name__ == "__main__":
    from monitor import ee_client

    if not ee_client.is_configured():
        sys.exit("Faltan credenciales de Earth Engine (.env). Ver README → Cómo correrlo.")
    from monitor.ndvi import serie_campana

    run(DATA_DIR, serie_campana)
```

- [ ] **Step 3:** `uv run pytest` → PASS. `make lint`. Commit: `feat: precompute script with injectable pipeline`.

---

