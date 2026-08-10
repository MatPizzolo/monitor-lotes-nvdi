# Monitor NDVI de Lotes — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Backend FastAPI (API-only) + frontend Next.js/Tailwind en Vercel que muestran la curva NDVI de lotes agrícolas con detección heurística de doble cultivo, funcionando sin red para los lotes precomputados.

**Architecture:** FastAPI en Cloud Run expone solo la API (cálculo en vivo contra Earth Engine, fenología, tiles). El frontend Next.js empaqueta `data/lotes.geojson` y `data/series/` en el build y los sirve estáticos desde Vercel; solo llama a la API para el dibujo en vivo. `fenologia.py` es puro; Earth Engine vive confinado en `ee_client.py` y `ndvi.py`.

**Tech Stack:** Python 3.12 + uv, FastAPI, Pydantic v2, numpy/scipy, earthengine-api · Next.js (App Router) + TypeScript + Tailwind, Leaflet, uPlot.

## Global Constraints

- Python 3.12, deps con `uv`. Type hints en todo. Pydantic v2.
- Ningún test toca la red ni necesita credenciales de GEE.
- `ee` solo se importa en `src/monitor/ee_client.py` y `src/monitor/ndvi.py` (y `scripts/precompute.py`).
- `fenologia.py` puro: sin red, sin estado, sin Earth Engine.
- Código/comentarios en inglés; strings visibles al usuario en español rioplatense con voseo.
- Frontend: presupuesto < 500 KB transferidos en carga inicial; Leaflet/uPlot/dibujo por `dynamic import` con `ssr: false`; sin librerías de componentes.
- No inventar geometrías de lotes: sin `data/lotes.geojson` real, la app muestra estado vacío con TODO.
- La app (frontend y API) arranca y sirve lo precomputado **sin credenciales de Earth Engine**.
- NDVI redondeado a 3 decimales; fechas ISO-8601; campaña = 1 jul → 30 jun.

---
# ~100 ha square near Río Cuarto (0.01° ≈ 1.1 km at this latitude for lat; lon scaled)
SQUARE = {"type": "Polygon", "coordinates": [[
    [-64.35, -33.10], [-64.35, -33.109], [-64.339, -33.109], [-64.339, -33.10], [-64.35, -33.10],
]]}

def test_superficie_reasonable():
    assert 80 < superficie_ha(SQUARE) < 130
