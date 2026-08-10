# Task 9 Report — Scaffold del frontend Next.js + copia de datos + tipos

## Resumen

Se scaffoldeó `frontend/` con `create-next-app@latest` (Next.js 16.3.0, TypeScript, Tailwind v4,
App Router, ESLint, npm), sin inicializar git (`--disable-git`, confirmado: no existe `.git` en
`frontend/` ni en ningún subdirectorio del repo). Se agregaron `leaflet`, `uplot` y
`@types/leaflet` como dependencias. Se creó el script de copia de datos, los tipos TS y los
helpers `lib/campanas.ts` y `lib/api.ts` tal como especifica el brief, y se purgó todo el contenido
de ejemplo de `create-next-app`.

## Comando de scaffold ejecutado

```
npx create-next-app@latest frontend --ts --tailwind --app --import-alias "@/*" \
  --use-npm --eslint --disable-git --yes
```

**Desvío del comando del brief:** se omitió `--no-src-dir`. La versión instalada de
`create-next-app` (16.x) ya no expone ese flag — el flag actual es `--src-dir` (opt-in) y el
default es *sin* `src/`, que es lo que pide el brief. Confirmado con `--help`: no hay `src/` en
el árbol generado. Ningún otro flag cambió.

Luego, dentro de `frontend/`:

```
npm i leaflet uplot
npm i -D @types/leaflet
```

## Archivos creados

- `frontend/` — proyecto Next.js completo (ver estructura abajo)
- `frontend/scripts/copy-data.mjs` — copia `data/lotes.geojson` y `data/series/` a
  `public/data/`; fallback de `FeatureCollection` vacía + warning si `data/lotes.geojson` no
  existe (es el caso actual: las geometrías reales las dibuja Mateo, no se inventan).
- `frontend/lib/types.ts` — `Etiqueta`, `Punto`, `Pico`, `Fenologia`, `Campana`, `Serie`,
  `LoteProps`, y `LoteFeature` (agregado; el brief la menciona en la lista de tipos a producir
  pero no la incluye en el snippet de código — se definió como
  `GeoJSON.Feature<GeoJSON.Polygon, LoteProps>`, que es el espejo correcto de un feature de
  `data/lotes.geojson` según `docs/DATOS.md §1`).
- `frontend/lib/campanas.ts` — `ETIQUETAS` (copy en español rioplatense, siempre "probable", nunca
  certeza) y `campanasDisponibles`.
- `frontend/lib/api.ts` — `fetchLotes`, `fetchSerie`, `postSerie`, verbatim del brief.

## Archivos modificados

- `frontend/package.json` — agregado `"predev"` y `"prebuild"` corriendo
  `node scripts/copy-data.mjs`, antes de `dev`/`build` respectivamente.
- `frontend/app/layout.tsx` — `<html lang="es">`, `metadata.title = "Monitor NDVI de Lotes"`,
  descripción en español rioplatense con voseo. Se quitaron las fuentes Geist de ejemplo (no
  pedidas, y hubieran quedado variables CSS huérfanas dado que `globals.css` se redujo al mínimo).
- `frontend/app/globals.css` — reducido a la única línea `@import "tailwindcss";` (en Tailwind v4
  ese import ya incluye la capa base; se quitaron las variables de tema/color-scheme de ejemplo).
- `frontend/app/page.tsx` — placeholder mínimo: `<h1>Monitor NDVI de Lotes</h1>` centrado. Todo el
  contenido de ejemplo de `create-next-app` (imágenes de Next/Vercel, links a templates/docs) fue
  eliminado. Task 10 construye la página real.

No se tocaron `public/*.svg` (assets de ejemplo sin referenciar ahora) ni `AGENTS.md`/`CLAUDE.md`
de `frontend/` — son artefactos que Next.js regenera solo en cada `next dev`/`build`; no forman
parte del contrato del brief.

## Verificación de la definición de "hecho"

- `npm run build` → **OK**. Corre `prebuild` (copy-data.mjs) primero, imprime el warning esperado
  `⚠ data/lotes.geojson no existe: se empaqueta una lista vacía`, y luego compila con Turbopack sin
  errores (`Compiled successfully`, TypeScript sin errores, 2 rutas estáticas generadas).
- `npm run lint` → **limpio**, sin salida de errores/warnings.
- `npx tsc --noEmit` → exit 0 (chequeo de tipos manual adicional, no pedido pero corrido para
  verificar `lib/types.ts` y el uso de `GeoJSON.*`).
- `frontend/public/data/lotes.geojson` existe tras el build, contenido exacto
  `{"type":"FeatureCollection","features":[]}`.
- `frontend/public/data/series/` existe (copiado desde `data/series/`, que hoy solo tiene
  `.gitkeep`; no hay series precomputadas todavía, comportamiento esperado).
- Confirmado: no se creó ningún directorio `.git` en `frontend/` ni en ningún punto del repo
  (`find` desde la raíz, `-name .git`, sin resultados). El log del scaffold mostró explícitamente
  `Skipping git initialization.`.
- No se ejecutó ningún comando `git` en toda la tarea, por instrucción explícita.
- `frontend/public/data/` ya estaba cubierto por `.gitignore` de la raíz del repo
  (`frontend/public/data/`, línea 22) — no hizo falta tocar `.gitignore`.
- `@types/geojson` está disponible transitivamente vía `@types/leaflet`, por lo que el namespace
  global `GeoJSON` usado en `lib/types.ts` y `lib/api.ts` resuelve sin declaraciones adicionales.

## Fix post-review (2026-08-09)

Review finding: `ETIQUETAS["cultivo-segunda"]` decía "Probable soja de segunda", una especie que
NDVI no puede distinguir. La propia ventana de SPEC §4 es "Cultivo de segunda o maíz tardío", y el
lote de apertura de la demo (`rio-cuarto-01`) está documentado como maíz tardío — se hubiera
mostrado como "probable soja", violando la honestidad del método (CLAUDE.md §Prioridades punto 3).

Cambio en `frontend/lib/campanas.ts` (única línea tocada):

```diff
-  "cultivo-segunda": "Probable soja de segunda",
+  "cultivo-segunda": "Probable soja de segunda o maíz tardío",
```

Verificación:

```
$ npm run lint
> frontend@0.1.0 lint
> eslint
(sin salida — limpio)

$ npx tsc --noEmit
(exit 0, sin salida)
```

No existe test suite para el frontend todavía (Task 12+ probablemente la agrega); no se corrió
`npm run build` de nuevo porque el cambio es un string sin impacto en el pipeline de datos ni en
tipos. No se ejecutó ningún comando git.

## Pendiente / fuera de alcance de esta tarea

- No se hizo commit (Step 6 del brief) por la regla explícita de no correr git en esta tarea.
  Queda a criterio de Mateo decidir cuándo commitear.
- `frontend/public/data/` y `frontend/public/*.svg` no fueron curados más allá de lo que pide el
  brief.
