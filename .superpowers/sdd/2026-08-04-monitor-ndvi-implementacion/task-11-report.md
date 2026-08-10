# Task 11 Report — Mapa Leaflet con lotes y basemap satelital

## Resumen

Implementados `frontend/components/LoteMap.tsx` (nuevo, copia verbatim del Step 1 del
brief — compiló sin ajustes) y `frontend/app/page.tsx` (modificado: estado `loteId`,
`dynamic import` de `LoteMap` con `ssr: false`, reordenado según SPEC §6).

## Archivos

- **Creado:** `frontend/components/LoteMap.tsx`
- **Modificado:** `frontend/app/page.tsx`

## Cambios en `page.tsx`

- Nuevo estado `loteId: string | null`, inicializado en `null`.
- `elegirLote` pasó de función declarada suelta a `useCallback(async (id) => {...}, [])`,
  para que el `useEffect` de `LoteMap` (que depende de `onSelect`) no se re-dispare en
  cada render — pedido explícito de la tarea, ya que en el brief original `elegirLote`
  se recreaba en cada render.
- `elegirLote` ahora también hace `setLoteId(id)` antes de pedir la serie.
- `LoteMap` se importa con `dynamic(() => import("@/components/LoteMap"), { ssr: false })`,
  igual que `SerieChart`.
- Orden de pantalla ajustado a SPEC §6 (mapa → selectores → gráfico): `<LoteMap>` se
  renderiza primero dentro de `<main>`, siempre (incluso con `lotes.length === 0`, para
  que el mapa se vea centrado en Río Cuarto aunque la lista esté vacía, tal como pide
  la nota de integración).
- **Ajuste no pedido explícitamente pero necesario para consistencia:** el `<select>`
  de lote pasó de no controlado (`defaultValue=""`) a controlado (`value={loteId ?? ""}`).
  Sin esto, tocar un lote en el mapa actualiza el resaltado del polígono pero el
  `<select>` seguía mostrando el placeholder — quedaban desincronizados los dos
  selectores del mismo estado. Es el único apartamiento del texto literal del brief.

## Verificación

1. **`npx tsc --noEmit`** → limpio, 0 errores. El código de `LoteMap.tsx` del brief
   compiló tal cual, sin necesitar el tipo de ajuste que hizo falta en Task 10.
2. **`npm run lint`** (eslint) → limpio, sin warnings.
3. **`npm run build`** → compila y prerenderiza `/` como contenido estático. El
   `prebuild` (`copy-data.mjs`) advierte, como es esperado, que `data/lotes.geojson`
   no existe todavía (TODO bloqueante de Mateo) y empaqueta una lista vacía.
4. **Chequeo funcional (Step 3, mismo procedimiento de Task 10):**
   - Copié `tests/fixtures/data/lotes.geojson` y
     `tests/fixtures/data/series/test-lote-01.json` a `frontend/public/data/`.
   - Levanté `npx next dev -p 3578` directo (sin `predev`, para no pisar la copia
     manual).
   - `curl` confirmó `200` en `/`, `/data/lotes.geojson` y
     `/data/series/test-lote-01.json`.
   - El HTML servido muestra el patrón esperado de `dynamic(..., { ssr: false })`:
     Next hace bail-out a client-side rendering para el árbol que contiene `LoteMap`
     (mensaje `Bail out to client-side rendering: next/dynamic` en el RSC payload,
     comportamiento normal y no un error real), y el HTML pre-hidratación cae en el
     estado vacío (`lotes.length === 0` antes de que el `useEffect` cliente corra
     `fetchLotes`) — igual que en Task 10.
   - Confirmé que el bundle de cliente correcto (`components_1ynqf-r._.js`) contiene
     tanto `LoteMap` como referencias a `leaflet`, es decir que el componente y su
     dependencia están empaquetados y se cargarán en el cliente.
   - **Limitación honesta, igual que en Task 10:** no hay navegador (Chrome/Chromium/
     Playwright) disponible en este entorno sandbox, así que no pude verificar
     visualmente que el mapa se pinta sobre el basemap satelital, que el clic en el
     polígono dispara `onSelect` y carga la curva, ni que el lote seleccionado se
     pinta de amarillo (`#facc15`) en el navegador real. La verificación quedó en:
     build/lint/tsc limpios, HTML/JSON servidos correctamente, y el componente + su
     dependencia (`leaflet`) confirmados presentes en el bundle de cliente que se le
     serviría al browser. Recomendado: abrir `http://localhost:PORT/` a mano, elegir
     "Lote de prueba" desde el mapa y desde el selector, y confirmar visualmente el
     resaltado amarillo y la atribución del basemap antes de dar la tarea por cerrada
     de punta a punta.
   - Detuve el server y borré la copia manual de fixtures
     (`frontend/public/data/lotes.geojson`, `frontend/public/data/series/test-lote-01.json`),
     dejando solo `series/.gitkeep`. Un `npm run build` posterior confirmó que
     `copy-data.mjs` vuelve a generar la lista vacía, sin rastros de la copia manual.

## Definición de "hecho"

- No hay `make test` de frontend; no aplica.
- `npm run lint` limpio: sí.
- Pipeline no tocado: n/a.
- Interfaz: no verificada en viewport 390px / Slow 4G por falta de navegador en este
  entorno — pendiente de chequeo manual (misma limitación reportada en Task 10).
- Texto visible: sin strings nuevos más allá de los del brief (atribución del basemap
  y `aria-label` del mapa), ya en español y coherentes con el registro de
  `docs/DOMINIO.md` y con la fórmula exacta de atribución de `docs/DATOS.md` §3
  ("Contiene datos Copernicus Sentinel modificados (2017-2026)").
- App arranca y sirve la lista de lotes sin credenciales de Earth Engine: confirmado
  (`LoteMap` solo consume el array de `lotes` que ya viene de `fetchLotes`, que lee
  JSON estático; no hay llamada a Earth Engine ni a `postSerie` en la carga inicial).
- El TODO de atribución del proveedor del basemap (verificar términos de Esri antes de
  publicar) se mantuvo tal cual venía en el brief, sin resolverlo — es una decisión de
  Mateo, no de esta tarea.

## Fix post-review: re-tocar el lote seleccionado descartaba la campaña elegida

**Hallazgo (Important):** `elegirLote` no tenía guarda contra re-seleccionar el lote ya
activo: tocar de nuevo el polígono amarillo en el mapa volvía a pedir la serie y
reseteaba `campana` a la última, descartando la campaña que el presentador había
elegido a mano.

**Fix aplicado (opción del ref, recomendada por el review, para mantener la identidad
estable de `elegirLote` de la que depende el efecto de `LoteMap`):**

```diff
-import { useCallback, useEffect, useState } from "react";
+import { useCallback, useEffect, useRef, useState } from "react";
@@
   const [loteId, setLoteId] = useState<string | null>(null);
+  const loteIdRef = useRef<string | null>(null);

   useEffect(() => {
     fetchLotes().then((fc) => setLotes(fc.features));
   }, []);

   const elegirLote = useCallback(async (id: string) => {
+    if (loteIdRef.current === id) return;
+    loteIdRef.current = id;
     setLoteId(id);
     const s = await fetchSerie(id);
     setSerie(s);
     setCampana(s.campanas.at(-1)?.campana ?? "");
   }, []);
```

`elegirLote` sigue teniendo dependencias `[]` (identidad estable, el efecto de
`LoteMap` no se re-dispara), pero ahora corta temprano si el id tocado es el mismo que
ya está activo, sin volver a pedir `fetchSerie` ni tocar `campana`.

No se tocaron los hallazgos Minor (inconsistencia de estilo en optional chaining,
reconstrucción completa de la capa GeoJSON en cada cambio) — quedan diferidos por
indicación explícita.

### Verificación del fix

```
$ npx tsc --noEmit
TSC OK

$ npm run lint
> frontend@0.1.0 lint
> eslint
LINT OK

$ npm run build
> frontend@0.1.0 prebuild
> node scripts/copy-data.mjs
⚠ data/lotes.geojson no existe: se empaqueta una lista vacía

> frontend@0.1.0 build
> next build

▲ Next.js 16.3.0 (Turbopack)
✓ Compiled successfully in 1441ms
  Running TypeScript ...
  Finished TypeScript in 1199ms ...
✓ Generating static pages using 5 workers (4/4) in 289ms
  Finalizing page optimization ...

Route (app)
┌ ○ /
└ ○ /_not-found
○  (Static)  prerendered as static content
```

Los tres comandos quedaron limpios tras el cambio. No se corrió de nuevo el chequeo
funcional con browser (misma limitación de entorno ya documentada arriba); el fix es
puntual (una guarda + un ref) sin cambio de lógica de fetch ni de render, así que el
riesgo de regresión es bajo pero la confirmación visual del comportamiento
(re-tocar el mismo lote ya no pisa la campaña elegida) sigue pendiente de un chequeo
manual.

## Nota sobre NO GIT

Por instrucción explícita de la tarea, no se hizo ningún commit ni se tocó el estado
de git (el repo tampoco está inicializado como git en este entorno). El Step 4 del
brief menciona un commit sugerido
(`feat: leaflet map with satellite basemap and lot selection`); queda pendiente para
quien gestione el repo.
