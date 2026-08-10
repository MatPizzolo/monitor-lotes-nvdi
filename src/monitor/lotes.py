"""Reference lots and precomputed series. Files only — no network, no DB.
The serie file IS the response (DATOS.md §1): no transformation in between."""

import json
from pathlib import Path


def load_lotes(data_dir: Path) -> dict:
    path = data_dir / "lotes.geojson"
    if not path.exists():
        # Safety net: the app must keep working before Mateo draws the real lots
        return {"type": "FeatureCollection", "features": []}
    return json.loads(path.read_text())


def load_serie(data_dir: Path, lote_id: str) -> dict | None:
    path = data_dir / "series" / f"{lote_id}.json"
    if not path.exists():
        return None
    return json.loads(path.read_text())
