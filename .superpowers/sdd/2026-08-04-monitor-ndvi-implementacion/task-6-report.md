# Task 6 Report — `ee_client.py`, `ndvi.py` y `POST /serie` con inyección

## Estado: DONE

## Resumen

Implementado el pipeline NDVI en vivo detrás de una dependency inyectable de FastAPI, siguiendo
TDD: el test del brief se escribió primero (falló por `ImportError: get_serie_fn`), luego se
implementaron `pipeline_info.py`, `ee_client.py`, `ndvi.py` y los cambios en `main.py`, verbatim
según `task-6-brief.md`.

## Archivos creados

- `src/monitor/pipeline_info.py` — constantes del pipeline (colección, máscara, umbrales), sin
  importar `ee`. Idéntico al brief.
- `src/monitor/ee_client.py` — `is_configured()` / `initialize()` idempotente. Único junto con
  `ndvi.py` que importa `ee`. Idéntico al brief.
- `src/monitor/ndvi.py` — `serie_campana()` y `tiles_url()`, pipeline SPEC §3 en el orden exacto
  (filter → shrink 20m → Cloud Score+ mask → NDVI → reduce mean/std/count → QC → sort). Único
  cambio respecto al brief: se eliminó `from datetime import date` porque no se usaba en el
  archivo y `ruff` (regla F401) lo marca como error — el resto es verbatim.
- `tests/test_api_serie_viva.py` — los 4 tests del brief, verbatim, más un fixture `autouse`
  (`_clear_cache`) que limpia `main._cache` antes de cada test (ver "Hallazgo" abajo).

## Archivos modificados

- `src/monitor/main.py` — se agregaron los imports (`hashlib`, `json as jsonlib`, `Callable`,
  `UTC`/`datetime`, `pipeline_info.PIPELINE_INFO`, `geo`, `schemas` nuevos), el caché en memoria
  `_cache`/`_tiles_cache`, `get_serie_fn()`, `POST /serie` y `GET /tiles/ndvi`. Contenido idéntico
  al Step 5 del brief; solo se reformateó con `ruff format` (envoltura de líneas largas e imports
  multilínea), sin cambios de lógica.

## Regla de imports (verificada)

- `ee` solo aparece en `src/monitor/ee_client.py` y `src/monitor/ndvi.py` (grep confirmado, cero
  otras coincidencias en `src/` ni `scripts/`).
- `main.py` importa `pipeline_info` a nivel de módulo; `ee_client` y `ndvi` se importan solo
  **dentro** de `get_serie_fn()` / `get_tiles()`, después (o como parte) del chequeo de
  credenciales.
- `env -i PATH=$PATH uv run python -c "from monitor.main import app"` (Step 7) importa sin error,
  sin `.env` ni variables `GEE_*` en el shell.

## Hallazgo y decisión de diseño (test pollution)

El test `test_serie_viva_uses_cache` del brief reutiliza el mismo `POLY` + campaña `"2022/23"`
que `test_serie_viva_happy_path`. Como `_cache` es un `dict` a nivel de módulo (deliberado: debe
sobrevivir entre requests durante la corrida en el stand), al ejecutar los tests en orden el
segundo test encontraba la entrada ya cacheada por el primero y el stub `counting` nunca se
llamaba (`calls == 0` en vez de `1`). Solución: un fixture `autouse` en el propio archivo de test
que limpia `main._cache` antes de cada test. No se tocó ninguna aserción de los tests dados por el
brief — es infraestructura de aislamiento, no un cambio de comportamiento del pipeline.

## Hallazgo menor (no bloqueante)

`get_serie_fn()` hace `from monitor import ee_client` de forma incondicional, incluso en el path
que termina en 503 (sin credenciales). Como `ee_client.py` importa `ee` a nivel de módulo, correr
`test_serie_viva_503_without_credentials` carga el paquete `earthengine-api` en memoria (sin red,
sin `ee.Initialize()`, sin credenciales). Es el comportamiento exacto del brief y no viola "ningún
test toca la red" (no hay I/O), pero técnicamente sí "carga" el símbolo `ee` en `sys.modules` para
ese único test. Los otros 3 tests de `test_api_serie_viva.py` overridean `get_serie_fn` vía
`app.dependency_overrides`, por lo que la dependency real (y por lo tanto `ee_client`/`ee`) nunca
se ejecuta en esos casos. Se deja documentado por transparencia; no se propone cambio porque
`earthengine-api` ya es una dependencia declarada del proyecto y no hay llamada de red real.

## Verificación de "hecho"

- `make test` (`uv run pytest`) → 29 passed, 0 failed, sin red ni credenciales.
- `make lint` (`ruff check` + `ruff format --check`) → limpio.
- No se tocó el pipeline precomputado (`data/series/`) — no aplica a esta tarea.
- No se tocó la interfaz — no aplica a esta tarea.
- No se agregó texto visible nuevo fuera de `SIN_EE` ("El cálculo en vivo no está disponible en
  este momento. Los lotes de la lista siguen funcionando."), que sigue el registro de
  `docs/DOMINIO.md` (español rioplatense, sin prometer de más).
- La app sigue arrancando y sirviendo `/lotes` sin credenciales de Earth Engine (Step 7 verificado
  con `env -i`).

## Nota

Por regla explícita de la tarea, no se ejecutó ningún comando `git` (ni `git status`, ni commit).
El Step 8 del brief (commit) se omite intencionalmente.

---

## Fix report — revisión de coordinador (2 Important + 1 Minor)

### 1. IMPORTANT — `filterDate` end-exclusive dropaba el 30 de junio

`ndvi._campaign_range` devolvía `f"{y}-07-01", f"{y+1}-06-30"`. EE's `filterDate(start, end)` trata
`end` como exclusivo, así que cualquier imagen capturada el 30 de junio quedaba silenciosamente
afuera de la campaña, violando SPEC (1 jul → 30 jun **inclusive**).

**Fix:** el límite superior ahora es `f"{y + 1}-07-01"` (un día después del 30 de junio), y se
documentó el motivo en el docstring de `_campaign_range`:

```python
def _campaign_range(campana: str) -> tuple[str, str]:
    """Campaign spans 1 Jul to 30 Jun INCLUSIVE (SPEC). `ee.filterDate(start, end)`
    treats `end` as exclusive, so the returned upper bound is 1 Jul of the next
    year — one day past 30 Jun — to keep imagery captured on 30 Jun itself."""
    y = campaign_start_year(campana)
    return f"{y}-07-01", f"{y + 1}-07-01"
```

`tiles_url` ya no depende de `_campaign_range`/`min`/`max`: en vez del hack
`min(end, fecha + "T23:59:59")`, ahora filtra directamente el día pedido con
`ee.Date(fecha)` → `ee.Date(fecha).advance(1, "day")`, que es exclusivo por diseño de EE y no
necesita el string-hacking previo:

```python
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
```

`campana` queda en la firma sin usarse en el cuerpo (documentado con comentario) porque
`main.py` sigue necesitándolo para la clave de `_tiles_cache` y para validar el pedido antes de
llegar acá. No dispara ningún lint (`ARG`/unused-argument no está en el ruleset del proyecto).

### 2 + 3. IMPORTANT/MINOR — `GET /tiles/ndvi` sin validación ni cobertura

Se agregó validación de `campana` (`schemas.validar_campana`, `ValueError` → 422 con el mensaje en
español que ya trae la función) y de `fecha` (`date.fromisoformat`, `ValueError` → 422
`"Fecha inválida: se espera AAAA-MM-DD."`), **antes** del chequeo de credenciales, en
`src/monitor/main.py`:

```python
@app.get("/tiles/ndvi")
def get_tiles(campana: str, fecha: str) -> dict:
    try:
        validar_campana(campana)
    except ValueError as e:
        raise HTTPException(422, detail=str(e)) from e
    try:
        date.fromisoformat(fecha)
    except ValueError as e:
        raise HTTPException(422, detail="Fecha inválida: se espera AAAA-MM-DD.") from e

    from monitor import ee_client

    if not ee_client.is_configured():
        raise HTTPException(503, detail=SIN_EE)
    key = f"{campana}|{fecha}"
    if key not in _tiles_cache:
        from monitor import ndvi

        _tiles_cache[key] = ndvi.tiles_url(campana, fecha)
    return {"url": _tiles_cache[key]}
```

Import agregado: `from datetime import UTC, date, datetime` y `validar_campana` sumado al import
existente de `monitor.schemas`.

Tests nuevos en `tests/test_api_serie_viva.py` (sin red, sin credenciales, sin overridear ninguna
dependency porque `get_tiles` no usa `Depends`):

```python
def test_tiles_503_without_credentials():
    r = TestClient(app).get("/tiles/ndvi", params={"campana": "2022/23", "fecha": "2022-10-12"})
    assert r.status_code == 503
    assert "lista" in r.json()["detail"]


def test_tiles_rejects_invalid_campana():
    r = TestClient(app).get("/tiles/ndvi", params={"campana": "2022", "fecha": "2022-10-12"})
    assert r.status_code == 422
    assert "Campaña inválida" in r.json()["detail"]


def test_tiles_rejects_invalid_fecha():
    r = TestClient(app).get("/tiles/ndvi", params={"campana": "2022/23", "fecha": "not-a-date"})
    assert r.status_code == 422
    assert "Fecha inválida" in r.json()["detail"]
```

Los dos tests de 422 corren **sin** credenciales configuradas y confirman que la validación se
ejecuta antes del chequeo de EE (si no fuera así, devolverían 503 en vez de 422). También se
extendió el fixture `autouse` `_clear_cache` para limpiar `main._tiles_cache` además de
`main._cache`, por la misma razón de aislamiento entre tests que motivó el fixture original.

### Comandos y salida

```
$ uv run pytest tests/test_api_serie_viva.py -v
...
tests/test_api_serie_viva.py::test_serie_viva_happy_path PASSED          [ 14%]
tests/test_api_serie_viva.py::test_serie_viva_validates_before_computing PASSED [ 28%]
tests/test_api_serie_viva.py::test_serie_viva_503_without_credentials PASSED [ 42%]
tests/test_api_serie_viva.py::test_serie_viva_uses_cache PASSED          [ 57%]
tests/test_api_serie_viva.py::test_tiles_503_without_credentials PASSED  [ 71%]
tests/test_api_serie_viva.py::test_tiles_rejects_invalid_campana PASSED  [ 85%]
tests/test_api_serie_viva.py::test_tiles_rejects_invalid_fecha PASSED    [100%]
======================== 7 passed, 1 warning in 1.35s =========================

$ uv run pytest
======================== 32 passed, 1 warning in 1.06s =========================

$ uv run ruff check src tests scripts
All checks passed!

$ uv run ruff format --check src tests scripts
18 files already formatted
```

Ningún comando `git` fue ejecutado (regla explícita de la tarea).
