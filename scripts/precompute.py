"""Regenerates data/series/ against Earth Engine. The only script that spends quota."""

import json
import sys
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from monitor.fenologia import analyze_campaign
from monitor.lotes import load_lotes
from monitor.pipeline_info import PIPELINE_INFO
from monitor.relato import comparativa as comparativa_texto
from monitor.relato import relato_campana
from monitor.schemas import Punto

DATA_DIR = Path(__file__).resolve().parents[1] / "data"


def campanas_desde(desde: str, hasta_year: int | None = None) -> list[str]:
    if hasta_year is None:
        now = datetime.now(UTC)
        # current campaign starts July 1st
        hasta_year = now.year if now.month >= 7 else now.year - 1
    first = int(desde.split("/")[0])
    return [f"{y}/{str(y + 1)[2:]}" for y in range(first, hasta_year + 1)]


def run(
    data_dir: Path, serie_fn: Callable, desde: str = "2017/18", hasta_year: int | None = None
) -> list[Path]:
    lotes = load_lotes(data_dir)["features"]
    out_dir = data_dir / "series"
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for feature in lotes:
        lote_id = feature["properties"]["id"]
        campanas = []
        previa = None  # tuple[str, Fenologia] | None: previous campaign feeds the comparison
        for campana in campanas_desde(desde, hasta_year):
            puntos_raw, borde = serie_fn(feature["geometry"], campana)
            puntos = [Punto(**p) for p in puntos_raw]
            feno = analyze_campaign([p.fecha for p in puntos], [p.ndvi for p in puntos], campana)
            comp = comparativa_texto(feno, campana, previa[1], previa[0]) if previa else None
            campanas.append(
                {
                    "campana": campana,
                    "puntos": [p.model_dump(mode="json") for p in puntos],
                    "fenologia": feno.model_dump(mode="json"),
                    "relato": relato_campana(feno),
                    "comparativa": comp,
                    "borde_no_recortado": borde,
                }
            )
            previa = (campana, feno)
        doc = {
            "esquema": 2,
            "lote_id": lote_id,
            "generado_en": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
            "pipeline": PIPELINE_INFO,
            "campanas": campanas,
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
