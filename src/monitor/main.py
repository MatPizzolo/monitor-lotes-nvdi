import hashlib
import json as jsonlib
from collections.abc import Callable
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from monitor import lotes
from monitor.fenologia import analyze_campaign
from monitor.geo import GeometriaInvalida, validar_poligono
from monitor.pipeline_info import PIPELINE_INFO
from monitor.relato import comparativa as comparativa_texto
from monitor.relato import relato_campana
from monitor.schemas import (
    CampanaSerie,
    Fenologia,
    FenologiaRequest,
    Punto,
    SerieRequest,
    SerieResponse,
    validar_campana,
)
from monitor.settings import settings

app = FastAPI(title="Monitor NDVI de Lotes", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

DATA_DIR = Path(__file__).resolve().parents[2] / "data"


def get_data_dir() -> Path:
    return DATA_DIR


@app.get("/lotes")
def get_lotes(data_dir: Annotated[Path, Depends(get_data_dir)]) -> dict:
    return lotes.load_lotes(data_dir)


@app.get("/lotes/{lote_id}/serie")
def get_serie(
    lote_id: str,
    data_dir: Annotated[Path, Depends(get_data_dir)],
    campanas: str | None = Query(default=None, description="ej: 2022/23,2023/24"),
) -> dict:
    serie = lotes.load_serie(data_dir, lote_id)
    if serie is None:
        raise HTTPException(404, detail=f"No encontramos el lote {lote_id!r}.")
    if campanas:
        wanted = set(campanas.split(","))
        serie = {**serie, "campanas": [c for c in serie["campanas"] if c["campana"] in wanted]}
    return serie


@app.post("/fenologia")
def post_fenologia(req: FenologiaRequest) -> Fenologia:
    fechas = [p.fecha for p in req.puntos]
    valores = [p.ndvi for p in req.puntos]
    return analyze_campaign(fechas, valores, req.campana)


_cache: dict[str, dict] = {}

SIN_EE = "El cálculo en vivo no está disponible en este momento. Los lotes de la lista siguen funcionando."


def get_serie_fn() -> Callable:
    from monitor import ee_client  # local import: keeps `ee` out of test collection

    if not ee_client.is_configured():
        raise HTTPException(503, detail=SIN_EE)
    from monitor import ndvi

    return ndvi.serie_campana


@app.post("/serie")
def post_serie(
    req: SerieRequest, serie_fn: Annotated[Callable, Depends(get_serie_fn)]
) -> SerieResponse:
    try:
        validar_poligono(req.geometria)
    except GeometriaInvalida as e:
        raise HTTPException(422, detail=str(e)) from e

    key = hashlib.sha256(
        (jsonlib.dumps(req.geometria, sort_keys=True) + ",".join(sorted(req.campanas))).encode()
    ).hexdigest()
    if key in _cache:
        return SerieResponse(**_cache[key])

    campanas = []
    previa: tuple[str, Fenologia] | None = None
    # Chronological order regardless of request order: "YYYY/YY" sorts lexicographically
    # the same as chronologically, and this matches the cache key above, which also sorts.
    for c in sorted(req.campanas):
        puntos_raw, borde = serie_fn(req.geometria, c)
        puntos = [Punto(**p) for p in puntos_raw]
        feno = analyze_campaign([p.fecha for p in puntos], [p.ndvi for p in puntos], c)
        comp = comparativa_texto(feno, c, previa[1], previa[0]) if previa else None
        campanas.append(
            CampanaSerie(
                campana=c,
                puntos=puntos,
                fenologia=feno,
                relato=relato_campana(feno),
                comparativa=comp,
                borde_no_recortado=borde,
            )
        )
        previa = (c, feno)

    resp = SerieResponse(generado_en=datetime.now(UTC), pipeline=PIPELINE_INFO, campanas=campanas)
    _cache[key] = resp.model_dump(mode="json")
    return resp


_tiles_cache: dict[str, str] = {}


@app.get("/tiles/ndvi")
def get_tiles(campana: str, fecha: str) -> dict:
    try:
        validar_campana(campana)
    except ValueError as e:
        raise HTTPException(422, detail=str(e)) from e
    try:
        date.fromisoformat(fecha)
    except ValueError as e:
        raise HTTPException(422, detail="Fecha inválida: se espera AAAA-MM-DD.") from e

    from monitor import ee_client

    if not ee_client.is_configured():
        raise HTTPException(503, detail=SIN_EE)
    key = f"{campana}|{fecha}"
    if key not in _tiles_cache:
        from monitor import ndvi

        _tiles_cache[key] = ndvi.tiles_url(campana, fecha)
    return {"url": _tiles_cache[key]}
