# Task 10 Report — Gráfico de serie con uPlot (banda de desvío + picos anotados)

## Resumen

Implementados `frontend/components/SerieChart.tsx` (nuevo) y `frontend/app/page.tsx`
(reescrito), siguiendo el brief verbatim, con un único ajuste de tipos necesario para
que `tsc --strict` compile.

## Archivos

- **Creado:** `frontend/components/SerieChart.tsx`
- **Modificado:** `frontend/app/page.tsx` (placeholder mínimo → página real con selector
  de lote, selector de campaña, gráfico y mensaje de doble cultivo)

## Desvío respecto al brief

El código del Step 1 tal cual estaba en el brief no compila bajo `strict: true` de este
proyecto:

```
components/SerieChart.tsx(37,7): error TS2322: Type 'AlignedData' is not assignable to
type '[xValues: number[] | TypedArray, ...yValues: (TypedArray | (number | null |
undefined)[])[]]'.
```

Causa: `let joined = data;` sin anotación explícita hace que TypeScript infiera el tipo
de `joined` a partir del control-flow type de `data` en ese punto (la rama tupla de la
unión `uPlot.AlignedData`), no del tipo declarado completo. La reasignación posterior
`joined = uPlot.join(...) as uPlot.AlignedData` (unión completa) ya no encaja ahí.

**Fix:** anotar explícitamente `let joined: uPlot.AlignedData = data;`. Es el único
cambio de código real respecto al brief; el resto es copia literal de los Steps 1 y 2.

## Verificación

1. **`npx tsc --noEmit`** → limpio (0 errores), tras el fix de tipos.
2. **`npm run lint`** (eslint) → limpio, sin warnings.
3. **`npm run build`** → compila y prerenderiza `/` como contenido estático. El
   `prebuild` hook (`copy-data.mjs`) corre normal y advierte que `data/lotes.geojson`
   no existe todavía (esperado — TODO bloqueante de Mateo), empaquetando una
   `FeatureCollection` vacía.
4. **Chequeo funcional (Step 3):**
   - Copié `tests/fixtures/data/*` a `frontend/public/data/` (lotes.geojson +
     series/test-lote-01.json).
   - Levanté el server con `npx next dev -p 3577` directo (sin `predev`, para no pisar
     la copia manual).
   - `curl` confirmó `200` en `/`, `/data/lotes.geojson` y
     `/data/series/test-lote-01.json`, y que el JSON servido es el fixture (lote
     "Lote de prueba", campañas "2022/23" y "2023/24").
   - El HTML de `/` contiene el título "Monitor NDVI de Lotes". El estado
     "Todavía no hay lotes de referencia cargados" aparece en el HTML pre-hidratación
     porque `page.tsx` es client component con fetch en `useEffect` — es el
     comportamiento esperado del patrón (SSR con estado inicial vacío, hidrata y
     puebla el `<select>` en el cliente).
   - **Limitación honesta:** no tengo automatización de navegador disponible en este
     entorno (sin Chrome/Chromium instalado, sin Playwright cacheado localmente para
     `npx` offline, sin MCP de captura de pantalla de web apps). No pude confirmar
     visualmente que el `<select>` se puebla tras hidratación ni que el gráfico uPlot
     se dibuja con la banda/picos en el DOM real de un browser. La verificación quedó
     en: build/lint/tsc limpios + endpoints HTTP correctos + JSON de fixtures
     correctamente servido. Recomendado: abrir `http://localhost:PORT/` a mano en un
     browser, elegir "Lote de prueba", y confirmar visualmente la curva antes de dar
     la tarea por cerrada de punta a punta.
   - Detuve el server (`pkill`) y borré la copia manual
     (`frontend/public/data/lotes.geojson` y `series/test-lote-01.json`), dejando solo
     `series/.gitkeep`. Un `npm run build` posterior confirmó que `copy-data.mjs`
     regenera `public/data/lotes.geojson` como `{"type":"FeatureCollection","features":[]}`
     (comportamiento esperado, sin `data/lotes.geojson` real todavía).

## Definición de "hecho" (parcial — no hay suite de tests de frontend)

- No hay `make test` de frontend; no aplica.
- `npm run lint` limpio: sí.
- Pipeline no tocado: n/a.
- Interfaz: no verificada en viewport 390px / Slow 4G por falta de navegador en este
  entorno — pendiente de chequeo manual por Mateo o en una sesión con browser
  disponible.
- Texto visible: es-AR con voseo, coherente con `docs/DOMINIO.md` (strings ya
  existentes en `lib/campanas.ts` y las nuevas de `page.tsx`/`SerieChart.tsx` no
  agregan strings nuevos visibles fuera de lo ya provisto por el brief).
- App arranca y sirve la lista de lotes sin credenciales de Earth Engine: confirmado
  (page.tsx solo llama a `fetchLotes`/`fetchSerie`, que leen JSON estático; no hay
  dependencia de `postSerie`/API en la carga inicial).

## Fix post-review: picos dibujados debajo del gráfico

**Hallazgo (Important):** en `frontend/components/SerieChart.tsx` la anotación de picos
estaba en `hooks.drawClear`. El ciclo de dibujo de uPlot es
`clearRect → fire("drawClear") → ejes+series → fire("draw")`, así que los puntos y las
etiquetas se pintaban ANTES que los ejes, la línea de NDVI y el relleno de la banda de
sd — quedaban tapados por detrás.

**Fix:** mover el callback de anotación, sin modificar su contenido, de
`hooks: { drawClear: [...] }` a `hooks: { draw: [...] }`, para que se pinte encima de
ejes/series/banda.

Cambio único en el archivo:

```diff
-        hooks: {
-          drawClear: [
+        hooks: {
+          draw: [
```

Se dejaron sin tocar, por indicación explícita, los hallazgos Minor pendientes:
wrap del tick de mes en el día ~365, falta de `ResizeObserver`, y falta de mensaje para
campañas sin puntos.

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
✓ Running next.config.ts took 116ms
  Creating an optimized production build ...
✓ Compiled successfully in 943ms
  Running TypeScript ...
  Finished TypeScript in 905ms ...
  Collecting page data using 5 workers ...
✓ Generating static pages using 5 workers (4/4) in 238ms
  Finalizing page optimization ...

Route (app)
┌ ○ /
└ ○ /_not-found
○  (Static)  prerendered as static content
```

Los tres comandos (`tsc --noEmit`, `npm run lint`, `npm run build`) quedaron limpios
tras el cambio. No se corrió de nuevo el chequeo funcional con browser (misma
limitación de entorno ya documentada arriba); el fix es de un solo nombre de hook, sin
cambio de lógica de dibujo, así que el riesgo de regresión es bajo pero la
confirmación visual sigue pendiente de un chequeo manual.

## Nota sobre NO GIT

Por instrucción explícita de la tarea, no se hizo ningún commit ni se tocó el estado
de git. El Step 4 del brief menciona un commit sugerido
(`feat: serie chart with sd band and peak annotations`); queda pendiente para quien
gestione el repo.
