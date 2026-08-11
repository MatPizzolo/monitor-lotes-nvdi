# Frontend del Monitor NDVI

Qué es el proyecto, de dónde salen los datos y cómo funciona el pipeline: [`../README.md`](../README.md).
Este archivo cubre solo el frontend.

## Stack

Next.js 16 (App Router) + React 19, TypeScript y Tailwind CSS v4. Leaflet + leaflet-draw para el mapa
y el dibujo de polígonos, uPlot para las series. Las dos librerías entran como componentes cliente
vía `dynamic import` con `ssr: false`, y la herramienta de dibujo se carga recién cuando se usa: el
presupuesto de carga inicial es chico y Next + React ya se comen buena parte.

## Cómo correrlo

```bash
npm install
npm run dev      # http://localhost:3000
npm run build
npm run lint
```

`predev` y `prebuild` corren `scripts/copy-data.mjs`, que copia `../data/lotes.geojson` y
`../data/series/` a `public/data/`. El repo raíz es la fuente de verdad; `public/data/` es un
artefacto de build y está gitignoreado. Si esos archivos no existen todavía, el script empaqueta una
colección vacía y avisa por consola en vez de romper el build.

## Variables de entorno

| Variable | Default | Para qué |
|---|---|---|
| `NEXT_PUBLIC_API_URL` | `""` | Base de la API en Cloud Run. Vacío = solo datos precomputados |

**Sin esta variable la app funciona igual**: `fetchLotes()` y `fetchSerie()` leen de `/data/`, que se
sirve estático. La API solo hace falta para el cálculo en vivo de un lote dibujado (`postSerie()`),
que sin `NEXT_PUBLIC_API_URL` falla con un mensaje explícito en vez de intentar una llamada rota.

## Archivos

```
app/
  layout.tsx
  page.tsx              # composición de la pantalla
components/
  LoteMap.tsx           # mapa Leaflet y capa de lotes
  SerieChart.tsx        # curva de NDVI con uPlot
  DrawTool.tsx          # dibujo de polígonos (carga bajo demanda)
  CampanaSelector.tsx   # selección y comparación de campañas
lib/
  api.ts                # datos precomputados + cliente de la API
  types.ts              # tipos de la respuesta de serie
  campanas.ts           # utilidades de campaña (1 jul → 30 jun)
scripts/
  copy-data.mjs         # copia data/ del repo raíz al build
```
