"""NDVI pipeline against Earth Engine (SPEC §3). Order matters:
filter → shrink 20m → Cloud Score+ mask → NDVI → reduce mean/std/count → QC → sort."""

import ee

from monitor import ee_client
from monitor.fenologia import campaign_start_year
from monitor.pipeline_info import (
    BUFFER_M,
    COLECCION,
    CS_UMBRAL,
    FRACCION_MINIMA_PIXELES,
    MASCARA,
    PIXEL_M2,
)


def _campaign_range(campana: str) -> tuple[str, str]:
    """Campaign spans 1 Jul to 30 Jun INCLUSIVE (SPEC). `ee.filterDate(start, end)`
    treats `end` as exclusive, so the returned upper bound is 1 Jul of the next
    year — one day past 30 Jun — to keep imagery captured on 30 Jun itself."""
    y = campaign_start_year(campana)
    return f"{y}-07-01", f"{y + 1}-07-01"


def serie_campana(geom: dict, campana: str) -> tuple[list[dict], bool]:
    ee_client.initialize()
    start, end = _campaign_range(campana)
    region = ee.Geometry(geom)
    shrunk = region.buffer(BUFFER_M)
    # buffer(-20) can empty a small lot: fall back to the original and flag it
    borde_no_recortado = bool(ee.Number(shrunk.area()).lte(0).getInfo())
    if borde_no_recortado:
        shrunk = region

    expected = shrunk.area().divide(PIXEL_M2)

    s2 = ee.ImageCollection(COLECCION).filterBounds(region).filterDate(start, end)
    cs = ee.ImageCollection(MASCARA)
    linked = s2.linkCollection(cs, ["cs"])

    def to_point(img: ee.Image) -> ee.Feature:
        masked = img.updateMask(img.select("cs").gte(CS_UMBRAL))
        ndvi = masked.normalizedDifference(["B8", "B4"]).rename("ndvi")
        stats = ndvi.reduceRegion(
            reducer=ee.Reducer.mean()
            .combine(ee.Reducer.stdDev(), sharedInputs=True)
            .combine(ee.Reducer.count(), sharedInputs=True),
            geometry=shrunk,
            scale=10,
            maxPixels=1e9,
        )
        return ee.Feature(
            None,
            {
                "fecha": img.date().format("YYYY-MM-dd"),
                "ndvi": stats.get("ndvi_mean"),
                "sd": stats.get("ndvi_stdDev"),
                "pixeles": stats.get("ndvi_count"),
                "esperados": expected,
            },
        )

    feats = linked.map(to_point).getInfo()["features"]
    puntos = []
    for f in feats:
        p = f["properties"]
        if p["ndvi"] is None or p["pixeles"] is None:
            continue
        if p["pixeles"] < FRACCION_MINIMA_PIXELES * p["esperados"]:
            continue  # QC: half-cloudy image would fake a dip (SPEC §3.5)
        puntos.append(
            {
                "fecha": p["fecha"],
                "ndvi": round(p["ndvi"], 3),
                "sd": round(p["sd"] or 0.0, 3),
                "pixeles": int(p["pixeles"]),
            }
        )
    puntos.sort(key=lambda x: x["fecha"])
    return puntos, borde_no_recortado


def tiles_url(campana: str, fecha: str) -> str:
    # `campana` isn't needed to pick the image (a single day fully determines it) but
    # stays in the signature: main.py uses it as part of the tiles cache key and to
    # validate the request before it ever reaches this function.
    ee_client.initialize()
    day = ee.Date(fecha)
    img = (
        ee.ImageCollection(COLECCION)
        .filterDate(day, day.advance(1, "day"))
        .map(lambda i: i.normalizedDifference(["B8", "B4"]))
        .median()
    )
    vis = {"min": 0.0, "max": 0.9, "palette": ["#a50026", "#f9f7ae", "#006837"]}
    return img.getMapId(vis)["tile_fetcher"].url_format
