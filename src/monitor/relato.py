"""Plain-language campaign summaries from phenology output.

Template-based on purpose: every sentence is assembled from fixed pieces,
so the wording can never overstate what the heuristic knows (CLAUDE.md:
honestidad del método — species are always "probable", never certain).
Pure module: no network, no Earth Engine, no state.
"""

from datetime import date

from monitor.fenologia import campaign_start_year
from monitor.schemas import Etiqueta, Fenologia, Pico

ETIQUETA_TEXTO: dict[Etiqueta, str] = {
    "cereal-invierno": "probable trigo o cebada",
    "cultivo-primera": "cultivo de primera",
    "cultivo-segunda": "probable soja de segunda o maíz tardío",
}

MESES = [
    "enero",
    "febrero",
    "marzo",
    "abril",
    "mayo",
    "junio",
    "julio",
    "agosto",
    "septiembre",
    "octubre",
    "noviembre",
    "diciembre",
]

SIN_CICLO = "No se detectó un ciclo de cultivo claro en esta campaña."

# Below these deltas the honest reading is "same as last campaign", not a number
DIAS_PARECIDOS = 5
PCT_PARECIDO = 5


def fecha_humana(d: date) -> str:
    if d.day <= 10:
        decena = "principios"
    elif d.day <= 20:
        decena = "mediados"
    else:
        decena = "fines"
    return f"{decena} de {MESES[d.month - 1]}"


def _pico_principal(feno: Fenologia) -> Pico | None:
    return max(feno.picos, key=lambda p: p.ndvi, default=None)


def relato_campana(feno: Fenologia) -> str:
    if not feno.picos:
        return SIN_CICLO
    if feno.doble_cultivo:
        invierno = next(p for p in feno.picos if p.etiqueta == "cereal-invierno")
        verano = next(p for p in feno.picos if p.etiqueta == "cultivo-segunda")
        return (
            f"Hubo dos cultivos: uno de invierno ({ETIQUETA_TEXTO[invierno.etiqueta]}) "
            f"con su mejor momento a {fecha_humana(invierno.fecha)}, y uno de verano "
            f"({ETIQUETA_TEXTO[verano.etiqueta]}) que picó a {fecha_humana(verano.fecha)}."
        )
    principal = _pico_principal(feno)
    assert principal is not None  # guarded by the empty-picos early return
    frase = (
        f"Hubo un cultivo ({ETIQUETA_TEXTO[principal.etiqueta]}), "
        f"con su mejor momento a {fecha_humana(principal.fecha)}."
    )
    otros = [p for p in feno.picos if p is not principal]
    if otros:
        frase += f" También se marcó otro pico menor a {fecha_humana(otros[0].fecha)}."
    return frase


def _dia_de_campana(d: date, campana: str) -> int:
    return (d - date(campaign_start_year(campana), 7, 1)).days


def comparativa(
    actual: Fenologia, campana_actual: str, anterior: Fenologia, campana_anterior: str
) -> str | None:
    pa = _pico_principal(actual)
    pb = _pico_principal(anterior)
    if pa is None or pb is None:
        return None
    dias = _dia_de_campana(pa.fecha, campana_actual) - _dia_de_campana(pb.fecha, campana_anterior)
    pct = round((pa.ndvi - pb.ndvi) / pb.ndvi * 100)
    if abs(dias) <= DIAS_PARECIDOS:
        cuando = f"en fechas parecidas a {campana_anterior}"
    elif dias > 0:
        cuando = f"{dias} días más tarde que en {campana_anterior}"
    else:
        cuando = f"{-dias} días más temprano que en {campana_anterior}"
    if abs(pct) <= PCT_PARECIDO:
        nivel = "a un nivel de verdor parecido"
    elif pct > 0:
        nivel = f"un {pct}% más arriba"
    else:
        nivel = f"un {-pct}% más abajo"
    return f"El mejor momento llegó {cuando}, {nivel}."
