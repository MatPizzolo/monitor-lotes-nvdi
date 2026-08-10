# Final fixes — Monitor NDVI de Lotes (FIX-NOW, post final-review.md)

Aplicadas las 6 correcciones de la sección A (FIX-NOW) del `final-review.md`. Sin cambios de git
(no es repo de git); todo verificado en el árbol de trabajo.

## F1 — HIGH · `make lint` fallaba en `scripts/precompute.py`

- **Qué cambió:** `uv run ruff format scripts/precompute.py` — reformateo automático (firma de
  `run()` en una línea con wrap, `campanas.append({...})` y el dict `doc` reformateados).
- **Archivo:** `scripts/precompute.py` (formato únicamente, sin cambios de lógica).
- **Evidencia:** `make lint` → `All checks passed!` / `20 files already formatted`.

## F2 — HIGH · `POST /fenologia` daba resultados incorrectos con puntos desordenados

- **Qué cambió:** en `analyze_campaign` (`src/monitor/fenologia.py:53-58`) se ordena una copia
  pareada de `(fechas, ndvi)` por fecha al inicio, antes de la interpolación en grilla:
  ```python
  if len(fechas) >= 2:
      fechas, ndvi = (list(t) for t in zip(*sorted(zip(fechas, ndvi))))
  ```
  Reasigna las variables locales `fechas`/`ndvi` a listas nuevas — no muta las listas que pasó el
  llamador (verificado con un test que compara identidad de contenido post-llamada). El guard
  `len(fechas) >= 2` evita el `ValueError` de `zip(*[])` con listas vacías/unitarias, donde el
  orden es irrelevante.
- **Archivo:** `src/monitor/fenologia.py:53-58`.
- **Test agregado:** `tests/test_fenologia.py::test_shuffled_points_still_detected` — toma la
  fixture `serie_doble_cultivo`, la mezcla con `random.Random(42).shuffle`, corre
  `analyze_campaign` y afirma `doble_cultivo is True` y `len(r.picos) == 2`; también afirma que
  las listas de entrada no fueron mutadas.
- **Evidencia:** `uv run pytest tests/test_fenologia.py -v` → 6 passed (era 5).

## F3 — MEDIUM · `POST /serie` sin cotas: CPU-DoS en validación + quema de cuota EE

- **Qué cambió (geometría):** en `src/monitor/geo.py` se agregó `MAX_VERTICES = 500` y un chequeo
  en `validar_poligono` que rechaza anillos de más de 500 vértices **antes** de `_is_simple`
  (el chequeo O(n²)):
  ```python
  if len(ring) - 1 > MAX_VERTICES:
      raise GeometriaInvalida(
          f"El polígono tiene demasiados vértices: el máximo es {MAX_VERTICES}."
      )
  ```
  Ubicado inmediatamente después del chequeo de anillo cerrado y antes de `_is_simple(ring)`.
  **Archivo:** `src/monitor/geo.py:11` (constante), `:55-58` (chequeo).
- **Qué cambió (campañas):** en `src/monitor/schemas.py`, `SerieRequest.campanas` ahora usa
  `Field(min_length=1, max_length=12)` en vez de `list[str]` sin cotas (import de `Field` agregado).
  **Archivo:** `src/monitor/schemas.py:5, 86-88`.
- **Tests agregados:**
  - `tests/test_geo.py::test_too_many_vertices_rejected` — anillo de 501 vértices distintos
    (simple, no auto-intersectante) rechazado con mensaje que matchea `"vértices"`.
  - `tests/test_schemas.py::test_serie_request_rejects_empty_campanas` — lista vacía → `ValidationError`.
  - `tests/test_schemas.py::test_serie_request_rejects_too_many_campanas` — 13 campañas válidas
    y distintas (`2010/11`…`2022/23`) → `ValidationError` (cap es 12).
- **Evidencia:** `uv run pytest tests/test_geo.py tests/test_schemas.py -v` → 7 + 7 passed.

## F4 — MEDIUM · `elegirLote` sin try/catch dejaba la UI muda y el lote bloqueado

- **Qué cambió:** en `frontend/app/page.tsx`, `elegirLote` (antes líneas 51-62) ahora envuelve
  `fetchSerie(id)` en `try/catch`. En el catch:
  - resetea `loteIdRef.current = null` para permitir reintentar el mismo lote,
  - limpia `setSerie(null)` para no dejar visible la curva del lote anterior con el título/selector
    ya apuntando al lote nuevo (evita el estado engañoso de "parece que cargó pero es otro lote"),
  - `setError(...)` con `e.message` si es `Error` (el de `fetchSerie` ya viene en español:
    `"No encontramos la serie del lote {id}"`), o el fallback en español rioplatense
    `"No pudimos cargar la serie de este lote. Probá de nuevo."` — reutiliza el mismo mecanismo
    `role="alert"` ya existente en el JSX (línea ~134-138), sin cambios ahí.
- **Archivo:** `frontend/app/page.tsx:51-68` (función `elegirLote` completa tras el cambio).
- **Verificación:** `npx tsc --noEmit` limpio, `npm run lint` limpio, `npm run build` limpio
  (no hay test unitario de componentes en este repo — frontend es HTML/JS sin framework de test;
  verificado por tipo y build, consistente con la definición de "hecho" del proyecto).

## F5 — LOW · `.dockerignore` no excluía `secrets/`

- **Qué cambió:** agregadas las entradas faltantes a `.dockerignore`:
  `secrets/`, `.superpowers/`, `.pytest_cache/`, `.ruff_cache/` (y normalizado `.venv` → `.venv/`
  para consistencia con el resto de las entradas de directorio).
- **Archivo:** `.dockerignore` (líneas nuevas al final).
- **Nota:** no se leyó ni imprimió contenido de `secrets/` ni de `.env` en ningún momento de este
  trabajo, según instrucción explícita.

## F6 — LOW · `.env.example` prometía knobs muertos y una ruta de key engañosa

- **Qué cambió:**
  - Eliminadas `SERIES_DIR` y `CACHE_TTL` — confirmado que `Settings` (`src/monitor/settings.py`)
    no tiene esos campos y `extra="ignore"` los descartaría en silencio; grep en `src/` y
    `scripts/` no encontró ninguna referencia a esos nombres.
  - `GEE_KEY_PATH` corregido de `../secrets/gee-key.json` (sugiere la key fuera del repo) a
    `secrets/<nombre-de-la-key>.json` (relativo a la raíz del repo, donde vive la key real según
    `.gitignore`), con el comentario actualizado para reflejar que el archivo no se commitea.
- **Archivo:** `.env.example`.

## Verificación final (definición de "hecho")

| Check | Resultado |
|---|---|
| `uv run pytest` | **38 passed** (era 34 antes de esta ronda; +4 tests: 1 en fenología, 1 en geo, 2 en schemas) |
| `make lint` | **All checks passed!** (era FAIL por F1) |
| `frontend: npx tsc --noEmit` | limpio |
| `frontend: npm run lint` | limpio |
| `frontend: npm run build` | limpio (Next 16.3, estático `/`) |

Ningún test nuevo toca la red ni requiere credenciales de Earth Engine — todos son unitarios sobre
`fenologia.py`, `geo.py` y `schemas.py` con fixtures/datos sintéticos, en línea con la regla del
proyecto ("Ningún test toca la red").

## Archivos tocados

- `scripts/precompute.py` (formato)
- `src/monitor/fenologia.py`
- `src/monitor/geo.py`
- `src/monitor/schemas.py`
- `frontend/app/page.tsx`
- `.dockerignore`
- `.env.example`
- `tests/test_fenologia.py`
- `tests/test_geo.py`
- `tests/test_schemas.py`
