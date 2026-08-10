"""Pipeline parameters, recorded verbatim in every serie file (DATOS.md §1).
No `ee` import here: main.py and tests must load this offline."""

COLECCION = "COPERNICUS/S2_SR_HARMONIZED"
MASCARA = "GOOGLE/CLOUD_SCORE_PLUS/V1/S2_HARMONIZED"
CS_UMBRAL = 0.60
BUFFER_M = -20
FRACCION_MINIMA_PIXELES = 0.60
PIXEL_M2 = 100  # Sentinel-2: 10m x 10m

PIPELINE_INFO = {
    "coleccion": COLECCION,
    "mascara": MASCARA,
    "cs_umbral": CS_UMBRAL,
    "buffer_m": BUFFER_M,
    "fraccion_minima_pixeles": FRACCION_MINIMA_PIXELES,
}
