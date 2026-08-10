# Final review — Monitor NDVI de Lotes (plan 2026-08-04, Tasks 0–14)

Reviewer: final integration review (post per-task reviews). Date: 2026-08-09.
Scope: delivered tree at repo root, no git history available.

**Verdict: FINDINGS — 6 FIX-NOW (2 high, 2 medium, 2 low), rest triaged KEEP-DEFERRED.**

Verification actually run (definición de hecho):

| Check | Result |
|---|---|
| `uv run pytest` | **34 passed**, 0 network/credential deps (real `.env` present; `sin_credenciales` fixture keeps 503 tests hermetic) |
| `make lint` | **FAIL** — `ruff format --check` rejects `scripts/precompute.py` (F1) |
| `frontend: npm run lint` | clean |
| `frontend: npx tsc --noEmit` | clean |
| `frontend: npm run build` | clean (Next 16.3, static `/`) |
| Boot sin credenciales | `env -i … "from monitor.main import app"` OK (9 routes); from a cwd sin `.env`: settings vacíos, boot OK, **`ee` no se importa** |
| `ee` confinement | `import ee` solo en `ee_client.py` y `ndvi.py` ✓ |
| Secret scan | no hay keys/mails de SA en `src/`, `frontend/`, `scripts/` ✓; key real vive en `secrets/` (gitignored ✓, **no dockerignored** → F5) |
| TODOs prometidos | geometrías reales (`page.tsx:141`, `copy-data.mjs:14`) ✓ · términos basemap (`LoteMap.tsx:28`) ✓ |
| `make docker` / LCP 390px | no verificable acá (sin daemon / sin browser) — ya parked al usuario en el ledger |

---

## A. FIX-NOW (antes de commitear como v1)

### F1 — HIGH · `make lint` falla (rompe la definición de hecho)
`scripts/precompute.py` no pasa `ruff format --check` (firma de `run()`, `campanas.append({...})`, dict `doc`).
**Fix:** `uv run ruff format scripts/precompute.py` y re-correr `make lint && make test`.

### F2 — HIGH · `POST /fenologia` devuelve resultados silenciosamente incorrectos con puntos desordenados (CONFIRMED)
Seam entre Task 3 y Task 5 que el review por-task descartó con "[ndvi.py ordena]": `ndvi.py` ordena, pero `POST /fenologia` pasa `req.puntos` del cliente tal cual a `analyze_campaign`, y `np.interp` exige `xs` creciente. Reproducido: la serie doble-cultivo de conftest, mezclada, pasa de `doble_cultivo=True, 2 picos` a `False, 0 picos` — sin error, resultado plausible y falso. Choca de frente con "honestidad del método" en un endpoint público.
**Fix (1 línea, mantiene `fenologia.py` puro):** al inicio de `analyze_campaign`, ordenar los pares: `fechas, ndvi = map(list, zip(*sorted(zip(fechas, ndvi))))` (con guard de lista vacía ya existente). Alternativa: ordenar en `post_fenologia`. Agregar un test con puntos desordenados.

### F3 — MEDIUM · `POST /serie`: input sin cotas → CPU-DoS en la validación y quema de cuota EE (CONFIRMED)
`_is_simple` es O(n²) sobre los vértices y corre antes de cualquier límite: medido, un anillo de 3.000 vértices tarda **2,4 s de CPU**; 10.000 → minutos, en un worker single-thread de Cloud Run público. Además `SerieRequest.campanas` no tiene largo máximo: con credenciales cargadas, un request de 50 campañas dispara 50 llamadas a EE (SPEC §2 dice validar "porque cada llamada cuesta").
**Fix:** en `validar_poligono`, rechazar temprano anillos de más de ~500 vértices con mensaje en español ("El polígono tiene demasiados puntos…") **antes** de `_is_simple`; en `SerieRequest`, `campanas: list[str] = Field(..., min_length=1, max_length=15)`.

### F4 — MEDIUM · `elegirLote` sin try/catch: un lote listado sin serie deja la UI muda y el lote queda bloqueado
`page.tsx:51-62`: `await fetchSerie(id)` sin catch. Si el archivo `/data/series/{id}.json` falta (escenario real: Mateo agrega un lote a `lotes.geojson` y no corre `make precompute` antes del build) el rechazo queda unhandled, no se muestra nada, y como `loteIdRef.current = id` ya se seteó, **re-tocar el mismo lote no reintenta** (early return). Es exactamente el "primer segundo de la demo" fallando en silencio.
**Fix:** envolver en try/catch, `setError(e.message)` (el mensaje de `fetchSerie` ya está en español) y resetear `loteIdRef.current = null` en el catch.

### F5 — LOW · `.dockerignore` no excluye `secrets/` (la key real está adentro del repo)
`secrets/monitor-lotes-nvdi-*.json` existe. `.gitignore` la cubre ✓, pero `.dockerignore` solo lista `frontend tests docs .git .venv .env node_modules`: el build context de `make docker` sube la key al daemon (no entra a la imagen — los `COPY` son explícitos — pero es un footgun a un `COPY . .` de distancia). Incluye también el minor deferido de Task 8.
**Fix:** agregar a `.dockerignore`: `secrets/`, `.superpowers/`, `.pytest_cache/`, `.ruff_cache/`, `.env.example` (opcional), `*.json` de keys por patrón.

### F6 — LOW · `.env.example` promete knobs que no existen
`SERIES_DIR` y `CACHE_TTL` no tienen campo en `Settings` (con `extra="ignore"` se descartan mudos): el data dir está hardcodeado y el caché en memoria no tiene TTL ni tope. Además `GEE_KEY_PATH=../secrets/…` sugiere la key fuera del repo, pero la real está en `./secrets/`.
**Fix:** borrar las dos variables muertas (o implementarlas — no hace falta para v1) y corregir el path de ejemplo a `secrets/gee-key.json`.

---

## B. Triage del ledger (deferred minors) — veredictos

| # | Ítem del ledger | Veredicto | Por qué |
|---|---|---|---|
| T2 | `PuntoFenologia` sin redondeo | **KEEP** | Es input crudo del cliente; el contrato de redondeo aplica a respuestas. Ruling correcto. |
| T3 | Picos fuera de ventana se descartan silencioso | **KEEP** | Diseño del SPEC §4 (etiquetar por ventana). |
| T3 | `medfilt` zero-pad en bordes | **KEEP** | Solo deprime los extremos (1 jul / 30 jun), que caen fuera de toda ventana de etiquetado. |
| T3 | `analyze_campaign` asume fechas ordenadas | **FIX-NOW → F2** | El "[ndvi.py ordena]" no cubre `POST /fenologia`. Confirmado roto. |
| T4 | Centroide pondera doble el vértice de cierre | **KEEP** | Check grueso de bbox-Argentina a propósito; el sesgo no cambia el veredicto en la práctica. |
| T4 | `_segments_intersect` sin type hints | **KEEP** | Nit, viene del plan verbatim. |
| T5 | `load_serie`/`load_lotes` sin try/except ante JSON corrupto | **KEEP** | Un archivo corrupto daría 500, pero es dato versionado en git y revisado en el diff de `make precompute` (definición de hecho); el camino feliz de la demo ni pasa por la API. Documentar como riesgo conocido. |
| T6 | Tiles sin máscara de nubes | **KEEP** | La integración visual de tiles es post-corte (plan, "Fuera de alcance"). Decisión consciente pendiente, bien anotada. |
| T6 | Corrección EE solo validada por lectura | **KEEP (bloqueado)** | Sin proyecto EE registrado no hay forma de validar. Acción del usuario ya anotada (NOTA ENV). |
| T7 | `generado_en` con microsegundos | **KEEP** | Cosmético; ISO-8601 válido. |
| T7 | Sin test del exit sin credenciales de `precompute.__main__` | **KEEP** | Guard trivial de 3 líneas, leído y correcto. |
| T8 | `make docker` sin daemon | **KEEP (usuario)** | Checklist manual antes del deploy del 10-ago. |
| T8 | `.superpowers/` fuera de `.dockerignore` | **FIX-NOW → F5** | Se pliega con `secrets/`, que es lo grave. |
| T9 | `Serie.pipeline` como `Record` laxo | **KEEP** | Del plan; el frontend nunca desestructura el pipeline. |
| T9 | `page.tsx` no listado en Files del brief | **KEEP** | Bookkeeping. |
| T10 | Ticks de mes envuelven en día ~365 | **KEEP** | Cosmético en el borde derecho del eje. |
| T10 | Sin ResizeObserver en `SerieChart` | **KEEP** | Rotar el celular deja el ancho viejo hasta re-render; aceptable v1, candidato a polish. |
| T10 | Sin mensaje para campaña sin puntos | **KEEP** | uPlot renderiza vacío sin crashear; raro con datos precomputados curados. |
| T10/11/13 | Chequeo visual browser pendiente | **KEEP (usuario)** | Junto con LCP 390px/Slow 4G (INFRA §6). |
| T11 | Optional chaining inconsistente (style vs click) | **KEEP** | `f.properties.id` en click: los features los dibuja Mateo con el contrato de DATOS.md §1; datos controlados. |
| T11 | Rebuild completo de capa por selección | **KEEP** | 8–10 lotes; correcto a esta escala. |
| T12 | Botón comparar visible con una campaña (no-op) | **KEEP** | Mandado por el plan; con datos reales (2017/18→) siempre hay ≥2 campañas. |
| T13 | `campanaActual` usa UTC (rollover 1-jul −3h AR) | **KEEP** | Ventana de exposición: unas horas, una vez al año, solo para el default del dibujo. |
| T13 | Toolbar de dibujo activa durante carga | **KEEP** | Mitigado por `cargandoRef` guard en `onPolygon`. |
| T13 | `elegirLote` sin guard de orden entre lotes distintos | **KEEP** | Escala baja (series locales, <50 ms); pero el catch de F4 toca la misma función — aprovechar el mismo edit si se quiere. |
| T14 | LCP 390px / Slow 4G sin medir | **KEEP (usuario)** | Peso medido 140–179 KB gz ≪ 500 KB; queda el chequeo manual. |
| ENV | Proyecto no registrado en Earth Engine | **KEEP (usuario, bloqueante para /serie vivo)** | Sin esto `POST /serie` con credenciales reales va a fallar en runtime; la red de seguridad (precomputado) no depende de esto. |

## C. Integración cruzada (dimensión A) — verificado sin drift

- **`schemas.py` ↔ `lib/types.ts` ↔ fixture de serie:** campo por campo idénticos (`Punto`, `Pico`, `Fenologia`, `Campana.borde_no_recortado` opcional en TS / default `False` en backend, `Serie.lote_id: string|null`, fechas string ISO). ✓
- **Etiquetas:** `Etiqueta` Literal (backend) ≡ union TS ≡ claves de `ETIQUETAS` — las tres coinciden exactamente; copy con "Probable…", nunca especie afirmada. ✓
- **`main.py` ↔ `api.ts`:** `POST {API}/serie` ↔ `@app.post("/serie")`; errores `{detail: string}` en 404/422/503 leídos como `body?.detail` ✓. Nota menor (KEEP): un 422 de validación Pydantic (no de `GeometriaInvalida`) trae `detail` como array y el mensaje mostrado sería ilegible — el frontend nunca genera ese request hoy.
- **`copy-data.mjs` ↔ DATOS.md §1:** copia verbatim `data/lotes.geojson` + `data/series/` → `public/data/`; lista vacía con warning si falta el geojson; `public/data/` gitignored ✓. Nota menor (KEEP): `cpSync` no limpia series huérfanas de builds previos en la máquina local (en Vercel el clone es limpio).
- **`precompute.run` ↔ `GET /lotes/{id}/serie` ↔ `fetchSerie`:** mismo documento (`esquema:1`, `pipeline` de `PIPELINE_INFO`, `generado_en` Z); la API sirve el archivo verbatim; el frontend lee la misma copia. Round-trip cerrado. ✓
- **Regla de imports:** `main.py` importa `pipeline_info`, jamás `ndvi`/`ee_client` a nivel módulo; verificado con `sys.modules` que `ee` no se carga al importar la app. ✓

## D. Seguridad / robustez (dimensión C)

- **CORS:** origins desde settings (CSV parseable), default `localhost:3000`, métodos GET/POST, sin `allow_credentials`. Falta setear `CORS_ORIGINS` de producción en Cloud Run (checklist deploy). OK.
- **Validación de inputs:** `/tiles/ndvi` valida campana+fecha antes de credenciales ✓; `/serie` valida geometría pre-EE ✓ pero sin cotas de tamaño (**F3**); `/lotes/{id}/serie`: `lote_id` sin validar formato — traversal bloqueado en la práctica porque uvicorn decodifica `%2F` antes del routing y el segmento no puede contener `/`; un regex de slug (`^[a-z0-9-]+$`) sería defensa en profundidad barata (KEEP, recomendado junto con F3).
- **Caches:** `_cache`/`_tiles_cache` sin tope ni TTL — para una jornada de stand está bien (y el `.env.example` que prometía TTL se corrige en F6). KEEP.
- **Secrets:** nada en código ✓; `.gitignore` cubre `.env`, `secrets/`, `*-key.json`, `monitor-lotes-nvdi-*.json` ✓; gap de `.dockerignore` = **F5**.
- **Nota:** venv local corre Python 3.13 (pyproject `>=3.12`, Docker `3.12-slim`). Tests pasan en 3.13; el deploy corre 3.12. Skew tolerable, anotado.

## E. Faltantes prometidos por el plan

Ninguno estructural: los tres TODOs bloqueantes existen y están donde el plan los pide; el estado vacío sin `data/lotes.geojson` funciona (verificado en build y en `GET /lotes`); atribución Copernicus en footer y en el mapa; heurística declarada como tal en código (docstring), API (etiquetas "probable") y UI (footer). El único "hecho" no cumplido hoy es `make lint` (F1).
