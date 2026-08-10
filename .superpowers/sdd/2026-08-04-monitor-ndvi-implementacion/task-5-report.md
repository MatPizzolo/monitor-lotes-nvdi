# Task 5 report — `lotes.py` + endpoints precomputados

## Qué se hizo

Implementado siguiendo TDD tal cual el brief:

1. Fixtures creadas verbatim: `tests/fixtures/data/lotes.geojson` y
   `tests/fixtures/data/series/test-lote-01.json`.
2. Test `tests/test_api_precomputado.py` agregado (verbatim del brief, con un ajuste de
   `ruff format` sobre el diccionario `body` de `test_fenologia_endpoint` — solo formato,
   sin cambio de comportamiento).
3. Confirmado que el test fallaba antes de implementar (`ImportError: cannot import name
   'get_data_dir'`).
4. Creado `src/monitor/lotes.py` con `load_lotes` y `load_serie`, ambos funciones puras de
   lectura de archivos (sin red, sin `ee`).
5. Modificado `src/monitor/main.py`: agregada dependency `get_data_dir`, y los tres
   endpoints `GET /lotes`, `GET /lotes/{lote_id}/serie` (con filtro opcional `campanas=`)
   y `POST /fenologia` (delega en `analyze_campaign`, puro).

## Verificación de la definición de "hecho"

- `make test` (`uv run pytest`): **25 passed**, ningún test nuevo toca red ni credenciales
  (las fixtures son archivos locales en `tests/fixtures/`).
- `make lint`: limpio (`ruff check` y `ruff format --check` ambos OK).
- No se tocó el pipeline (`ndvi.py`/`ee_client.py`) ni `data/series/` real — no aplica
  `make precompute`.
- No se tocó la interfaz — no aplica verificación de viewport/4G.
- No se agregó texto visible nuevo salvo el mensaje 404, ya en español rioplatense
  ("No encontramos el lote {id!r}."), consistente con el registro de `docs/DOMINIO.md`.
- Verificado manualmente que la app sigue arrancando y sirviendo `/lotes` con
  `FeatureCollection` vacía **sin `data/lotes.geojson` real presente** y sin credenciales
  de Earth Engine configuradas (se instanció `TestClient(app)` contra el `DATA_DIR` real
  del repo, que no tiene `lotes.geojson`, y devolvió 200 con lista vacía).
- `get_data_dir` queda como dependency inyectable; los tests la overridean vía
  `app.dependency_overrides`, tal como pide el contrato.
- Ningún módulo nuevo importa `ee`.

## Archivos

- Creado: `src/monitor/lotes.py`
- Modificado: `src/monitor/main.py`
- Creado: `tests/test_api_precomputado.py`
- Creado: `tests/fixtures/data/lotes.geojson`
- Creado: `tests/fixtures/data/series/test-lote-01.json`

## Notas / concerns

- No se hizo ningún commit (regla explícita de esta tarea: sin git).
- El directorio `data/` real del repo todavía no existe (`data/lotes.geojson` real está
  pendiente de que Mateo dibuje los lotes, según `CLAUDE.md`). Esto es esperado y la red
  de seguridad (`load_lotes` devolviendo FeatureCollection vacía) lo cubre correctamente.
