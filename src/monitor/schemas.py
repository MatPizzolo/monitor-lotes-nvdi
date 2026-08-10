import re
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

Etiqueta = Literal["cereal-invierno", "cultivo-primera", "cultivo-segunda"]

CAMPANA_RE = re.compile(r"^(\d{4})/(\d{2})$")


def _round3(v: float) -> float:
    return round(v, 3)


class Punto(BaseModel):
    fecha: date
    ndvi: float
    sd: float
    pixeles: int

    @field_validator("ndvi", "sd")
    @classmethod
    def _round(cls, v: float) -> float:
        return _round3(v)


class PuntoFenologia(BaseModel):
    fecha: date
    ndvi: float


class Pico(BaseModel):
    fecha: date
    ndvi: float
    prominencia: float
    etiqueta: Etiqueta
    observaciones: int

    @field_validator("ndvi", "prominencia")
    @classmethod
    def _round(cls, v: float) -> float:
        return _round3(v)


class Fenologia(BaseModel):
    picos: list[Pico]
    doble_cultivo: bool


class CampanaSerie(BaseModel):
    campana: str
    puntos: list[Punto]
    fenologia: Fenologia
    # Plain-language summaries (relato.py). Optional: esquema-1 files lack them.
    relato: str | None = None
    comparativa: str | None = None
    borde_no_recortado: bool = False


class PipelineInfo(BaseModel):
    coleccion: str
    mascara: str
    cs_umbral: float
    buffer_m: int
    fraccion_minima_pixeles: float


class SerieResponse(BaseModel):
    esquema: int = 2
    lote_id: str | None = None
    generado_en: datetime
    pipeline: PipelineInfo
    campanas: list[CampanaSerie]


def validar_campana(value: str) -> str:
    m = CAMPANA_RE.match(value)
    if not m:
        raise ValueError(f"Campaña inválida: {value!r}. Formato esperado: 2022/23")
    start, end2 = int(m.group(1)), int(m.group(2))
    if (start + 1) % 100 != end2:
        raise ValueError(f"Campaña inválida: {value!r}. Los años deben ser consecutivos")
    return value


class SerieRequest(BaseModel):
    geometria: dict
    # Every entry is a live Earth Engine call (SPEC §2): cap it so a single
    # request can't quietly burn quota or block the worker.
    campanas: list[str] = Field(min_length=1, max_length=12)

    @field_validator("campanas")
    @classmethod
    def _valid(cls, v: list[str]) -> list[str]:
        return [validar_campana(c) for c in v]


class FenologiaRequest(BaseModel):
    campana: str
    puntos: list[PuntoFenologia]

    @field_validator("campana")
    @classmethod
    def _valid(cls, v: str) -> str:
        return validar_campana(v)
