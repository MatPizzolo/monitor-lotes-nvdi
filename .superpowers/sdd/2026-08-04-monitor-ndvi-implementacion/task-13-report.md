# Task 13 — Report: Dibujo en vivo contra la API

## Resumen

Implementado el flujo de dibujo de un lote propio sobre el mapa, con carga bajo demanda de
`leaflet-draw` y conexión a `POST /serie`. Sin git (regla dura de la tarea): no se creó ningún
commit.

## Archivos

- **Creado:** `frontend/components/DrawTool.tsx` — verbatim del brief. `"use client"`, importa
  `leaflet-draw` (JS + CSS) a nivel de módulo, agrega un `L.Control.Draw` (solo polígono) al mapa
  recibido por prop, y notifica `onPolygon(geometry)` en `L.Draw.Event.CREATED`. Limpia control y
  listeners en el cleanup del `useEffect`.
- **Modificado:** `frontend/components/LoteMap.tsx` — agregada prop opcional
  `onMapReady?: (m: L.Map) => void`, invocada una vez, inmediatamente después de `L.map(...)` en el
  `useEffect` de creación (que sigue corriendo una sola vez al montar). Se agregó
  `// eslint-disable-next-line react-hooks/exhaustive-deps` en ese efecto porque `onMapReady` se
  lee intencionalmente solo en el momento de creación, no en cada cambio de prop.
- **Modificado:** `frontend/app/page.tsx`:
  - `const DrawTool = dynamic(() => import("@/components/DrawTool"), { ssr: false })` a nivel de
    módulo (junto a `SerieChart`/`LoteMap`) — es la forma correcta en este Next.js (16.3.0): el
    doc `node_modules/next/dist/docs/01-app/02-guides/lazy-loading.md` dice explícitamente que
    `dynamic()` no puede invocarse dentro del render y debe vivir en el top level del módulo. El
    "bajo demanda" no depende de *cuándo se llama* `dynamic()`, sino de *cuándo se monta* el
    componente: `<DrawTool />` solo aparece en el árbol cuando `dibujando && mapa` son verdaderos,
    así que el chunk recién se pide al tocar "Dibujar mi lote". Mismo patrón ya usado por
    `SerieChart` en este archivo.
  - Nuevos estados: `mapa: L.Map | null`, `dibujando: boolean`, `cargando: boolean`,
    `error: string | null`; `campanaRef` (sincronizado por `useEffect`, no durante el render —
    ver nota de lint abajo) para que `onPolygon` lea la campaña vigente sin tener que
    recrearse en cada cambio de `campana`.
  - Botón "Dibujar mi lote" (deshabilitado hasta que el mapa esté listo o mientras `cargando`);
    al tocarlo, `dibujando=true`. Mientras se dibuja: texto guía + botón "Cancelar dibujo".
  - `onPolygon`: `cargando=true` → `postSerie(geom, [objetivo])` (con `objetivo = campana elegida
    || campanaActual()`) → en éxito, `setSerie(resultado)`, `loteId=null`, `compararCon=null`,
    `dibujando=false`; en error, `setError(mensaje)` (el `detail` en español del backend, tal cual
    lo lanza `postSerie` en `lib/api.ts`). `finally` baja `cargando`.
  - Spinner: `<p>Calculando contra el satélite… puede tardar unos segundos</p>` visible mientras
    `cargando`.
  - Error: `<p role="alert">{error}</p>` — accesible, texto verbatim del backend.
  - Título: `tituloLote` — `"Tu lote"` si `serie.lote_id === null`; si no, el `nombre` del lote de
    referencia (buscado en `lotes` por `id`), con fallback al propio `lote_id`.
  - `elegirLote` ahora también resetea `dibujando=false` y `error=null` al elegir un lote de
    referencia, además del `compararCon=null` que ya reseteaba — cumple "reset limpio de estado de
    dibujo al volver a un lote de referencia". Como `<DrawTool>` deja de montarse cuando
    `dibujando` pasa a `false`, su `useEffect` de cleanup remueve el control de dibujo y el
    `FeatureGroup` del mapa automáticamente.
- **Modificado:** `frontend/lib/campanas.ts` — agregado `campanaActual(ahora = new Date())`, que
  calcula la campaña vigente (1 jul → 30 jun) para el caso en que se dibuja un lote sin haber
  elegido antes ningún lote de referencia (no hay campaña "actual" implícita en ese caso).
- **Dependencias** (`frontend/package.json`): agregadas exactamente las dos pedidas —
  `"leaflet-draw": "^1.0.4"` (dependency) y `"@types/leaflet-draw": "^1.0.13"` (devDependency).
  Nada más.

## Verificación

- **`npx tsc --noEmit`**: limpio, sin errores.
- **`npm run lint`** (`eslint`, incluye `eslint-config-next` core-web-vitals + typescript): limpio.
  Nota: en el primer intento, sincronizar `campanaRef.current = campana` directamente en el cuerpo
  del componente disparó el error nuevo de React (`react-hooks/refs`: *"Cannot access refs during
  render"*) — se corrigió moviendo esa asignación a un `useEffect([campana])`.
  Verifiqué además que no quedó ningún `eslint-disable` sin uso
  (`eslint --report-unused-disable-directives`), incluyendo el que se agregó en `LoteMap.tsx`.
- **`npm run build`** (Turbopack, Next 16.3.0): compila y tipa OK, genera `/` como página estática.
- **Evidencia de code-splitting bajo demanda** (requisito explícito de la tarea):
  - El HTML inicial de `/` (`next start` + `curl http://localhost:3100/`) solo referencia estos
    chunks JS: `08ttfj81-47mu.js`, `09lgyggnhjlha.js`, `0cz1d0mv5g_q7.js`, `0uiheilk6g3wo.js`,
    `229cunttxv8pp.js`, `3fntmmi971322.js`, `turbopack-1000bwqb18rvs.js`.
  - `grep -l "leaflet-draw\|Control\.Draw" .next/static/chunks/*.js` da como único resultado
    `0fk68pem6bzr9.js` (68 KB) — **no está en la lista anterior**, o sea, no se descarga con la
    carga inicial de la página.
  - Ese chunk aparece referenciado desde `229cunttxv8pp.js` (que sí es parte del bundle inicial)
    dentro de un loader de importación dinámica:
    `Promise.all(["static/chunks/0fk68pem6bzr9.js","static/chunks/37ux7yg4q_1bo.js","static/chunks/0dhpn9uqrwss1.css"].map(t=>e.l(t)))` — es decir, solo el *código que sabe pedirlo* vive en el
    bundle inicial; el contenido pesado se busca recién cuando `<DrawTool>` se monta.
  - `37ux7yg4q_1bo.js` (Leaflet base, 148 KB) es un chunk **compartido** entre el grupo de
    `LoteMap` (que ya lo carga al abrir el mapa) y el de `DrawTool`: no se duplica, y para el
    usuario que ya tiene el mapa abierto el costo marginal de "Dibujar mi lote" es solo el chunk
    de 68 KB de `leaflet-draw` + su CSS.
- **Smoke test funcional contra el backend real** (sin credenciales de Earth Engine):
  1. `uv run uvicorn monitor.main:app --port 8000 --app-dir src` desde la raíz del repo. Arrancó
     sin `.env` ni variables `GEE_*` seteadas (`src/monitor/settings.py` las tiene todas con
     default `""`).
  2. `curl http://localhost:8000/lotes` → `200` (confirma que el server sirve sin credenciales).
  3. `curl -X POST http://localhost:8000/serie` con un polígono válido (~100 ha cerca de Río
     Cuarto) y `campanas: ["2023/24"]` → **`503`** con body
     `{"detail":"El cálculo en vivo no está disponible en este momento. Los lotes de la lista siguen funcionando."}`
     — es exactamente el string que `lib/api.ts::postSerie` propaga tal cual vía `throw new
     Error(body.detail)`, y que en la UI aparece verbatim en el `<p role="alert">`.
  4. Nota: sin credenciales, `get_serie_fn` (la dependency de FastAPI) tira el 503 *antes* de que
     el body del endpoint llegue a `validar_poligono`, así que no pude ejercitar el camino 422 con
     el server real en este estado — es comportamiento esperado del backend (revisado en
     `src/monitor/main.py`), no un bug de esta tarea. El camino 422 ya está cubierto por el
     `try/catch` genérico de `postSerie`/`onPolygon`, que muestra cualquier `detail` tal cual sin
     importar el código de estado.
  5. Levanté también `next dev` en el puerto 3200 con `NEXT_PUBLIC_API_URL=http://localhost:8000`
     apuntando al backend real — bootea OK, `GET /` → `200`, sin cambios de config necesarios más
     allá de la env var (ver `frontend/lib/api.ts:3`).
  6. Maté ambos procesos (`kill` por puerto) al terminar; no quedaron servidores corriendo.
- **Pendiente de verificación manual en navegador** (no lo pude hacer desde este agente, no hay
  herramienta de browser disponible en esta sesión):
  - Que tocar "Dibujar mi lote" muestre el control de Leaflet.Draw sobre el mapa y que dibujar un
    polígono cierre la forma correctamente (comportamiento de `leaflet-draw`, librería de terceros
    no testeada acá).
  - Que el mensaje 503 realmente se vea en pantalla dentro del `role="alert"` (la lógica está
    verificada por tipo/lint/curl, pero no hay captura de pantalla).
  - Viewport 390 px / throttling Slow 4G — explícitamente diferido (no es parte de esta tarea; el
    pulido final de layout/copy es Task 14).

## Decisiones no forzadas por el brief (documentadas para que Mateo las revise)

- Agregué un botón "Cancelar dibujo" y un texto guía mientras `dibujando` está activo — no estaba
  en el brief textual, pero sin él no había forma de salir del modo dibujo sin completar un
  polígono. Es coherente con el patrón ya existente de "Dejar de comparar".
- El título (`h2`) que muestra "Tu lote" / nombre del lote de referencia es nuevo: no existía
  ningún elemento de título antes de esta tarea. Lo puse entre el bloque de selectores y el botón
  "Comparar campañas".
- `campanaActual()` es una función nueva y necesaria porque el estado `campana` puede estar vacío
  (`""`) si el usuario dibuja sin haber elegido antes un lote de referencia; sin un fallback, ese
  string vacío rompería la validación de formato de campaña del backend (`CAMPANA_RE`).

## Definición de "hecho" (checklist del proyecto)

- `make test` / tests de red: no se tocó ningún módulo Python; no hay tests nuevos que agregar acá.
- `make lint`: no corrí el lint de Python (no se tocó `src/`); `npm run lint` del frontend, limpio.
- Pipeline/`data/series/`: no tocado.
- Interfaz: cambios de UI no verificados visualmente en 390 px / Slow 4G (queda para Task 14 según
  su propio brief, que es justamente la tarea de pulido de accesibilidad y presupuesto).
- Texto visible nuevo: "Dibujar mi lote" (verbatim del brief), "Marcá los vértices de tu lote sobre
  el mapa.", "Cancelar dibujo", "Calculando contra el satélite… puede tardar unos segundos"
  (verbatim del brief), "Tu lote" (verbatim del brief) — todo en voseo, registro de
  `docs/DOMINIO.md`.
- La app sigue arrancando y sirviendo sin credenciales de Earth Engine: confirmado con el smoke
  test (paso 1-3 arriba).

## Fix post-review: carrera entre dibujo y selección de lote de referencia

**Hallazgo (Importante, revisión de código):** `onPolygon` no tenía protección contra
solicitudes concurrentes/obsoletas: (a) el toolbar de `leaflet-draw` seguía activo mientras
`cargando` estaba en `true`, así que un segundo polígono podía disparar un `postSerie` en
paralelo; (b) si el usuario elegía un lote de referencia mientras un dibujo estaba en vuelo, la
respuesta obsoleta podía sobrescribir `loteId`/`serie` sin chequeo alguno al llegar.

**Fix aplicado** en `frontend/app/page.tsx`, con un ref de secuencia monotónica (sin
`AbortController`):

- `const requestSeq = useRef(0)` y `const cargandoRef = useRef(false)` (este último sincronizado
  vía `useEffect(() => { cargandoRef.current = cargando }, [cargando])`, mismo patrón ya usado
  para `campanaRef`, para no repetir el error de lint de "refs during render" del intento
  original).
- `onPolygon`: al entrar, `if (cargandoRef.current) return;` descarta cualquier polígono nuevo
  mientras uno sigue en vuelo (parte a — el control de `leaflet-draw` puede seguir técnicamente
  activo, pero ya no dispara una segunda llamada). Toma `const seq = ++requestSeq.current;` antes
  de llamar a `postSerie`; al resolver, `if (seq !== requestSeq.current) return;` descarta la
  respuesta si quedó obsoleta (parte b). En el `catch`, el `setError` ahora solo se aplica
  `if (seq === requestSeq.current)`, para no mostrar un error de una request que el usuario ya
  abandonó. El `finally` sigue bajando `cargando` incondicionalmente (correcto: libera el spinner
  sin importar si la respuesta se terminó aplicando o no).
- `elegirLote`: inmediatamente después de pasar el guard de `loteIdRef`, `requestSeq.current++`
  — cualquier dibujo en vuelo queda obsoleto en el instante en que el usuario navega a un lote de
  referencia, sin esperar a que la promesa de `postSerie` resuelva.
- No se tocó el hallazgo Menor de `campanaActual` (UTC vs hora local) — queda diferido, según lo
  indicado.

**Verificación del fix:**

```
$ npx tsc --noEmit -p tsconfig.json
(sin salida — limpio)

$ npm run lint
> frontend@0.1.0 lint
> eslint
(sin salida — limpio)

$ npm run build
> frontend@0.1.0 prebuild
> node scripts/copy-data.mjs
⚠ data/lotes.geojson no existe: se empaqueta una lista vacía

> frontend@0.1.0 build
> next build

▲ Next.js 16.3.0 (Turbopack)
✓ Compiled successfully in 893ms
  Running TypeScript ...
  Finished TypeScript in 1084ms ...
✓ Generating static pages using 5 workers (4/4) in 350ms

Route (app)
┌ ○ /
└ ○ /_not-found
○  (Static)  prerendered as static content
```

Sin git, según la regla dura de la tarea — no se creó ningún commit.
