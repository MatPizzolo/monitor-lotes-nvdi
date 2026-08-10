# Task 2 Report: Esquemas Pydantic del contrato de API

## Status
DONE

## Summary
Implemented all Pydantic schemas for the API contract as specified in the task brief. All 6 tests pass, linting is clean.

## Test Output
```
tests/test_schemas.py::test_serie_request_accepts_valid_campana PASSED   [ 16%]
tests/test_schemas.py::test_serie_request_rejects_malformed_campana[2022] PASSED [ 33%]
tests/test_schemas.py::test_serie_request_rejects_malformed_campana[22/23] PASSED [ 50%]
tests/test_schemas.py::test_serie_request_rejects_malformed_campana[2022/24] PASSED [ 66%]
tests/test_schemas.py::test_serie_request_rejects_malformed_campana[2022-23] PASSED [ 83%]
tests/test_schemas.py::test_pico_rounds_ndvi_to_3_decimals PASSED        [100%]

6 passed in 0.08s
```

Full suite (including existing tests):
```
8 passed in 0.10s
```

## Files Created/Modified
- **Created:** `src/monitor/schemas.py` — All Pydantic models for API contract
  - `Etiqueta` type alias with 3 literal values
  - `Punto`, `PuntoFenologia`, `Pico`, `Fenologia`, `CampanaSerie` models
  - `PipelineInfo`, `SerieResponse` models
  - `SerieRequest`, `FenologiaRequest` models with campaign validation
  - Campaign format validation (`CAMPANA_RE`) and `validar_campana()` helper
  - NDVI rounding to 3 decimals via field validators

- **Created:** `tests/test_schemas.py` — Test cases covering:
  - Valid campaign format acceptance
  - Rejection of malformed campaign formats (4 test cases)
  - NDVI rounding to 3 decimals in `Pico` model

## Implementation Details

### Campaign Validation
- Format: `^\d{4}/\d{2}$` (e.g., "2022/23")
- Years must be consecutive: if first year is YYYY, second must be (YY+1) % 100
- Validates both `SerieRequest.campanas` and `FenologiaRequest.campana`

### NDVI Rounding
- All float fields for NDVI values round to 3 decimals
- Applied to `Punto` (ndvi, sd fields) and `Pico` (ndvi, prominencia fields)
- Using custom `_round3()` helper and Pydantic field validators

### Code Quality
- ✓ Follows brief specification exactly
- ✓ Type hints throughout
- ✓ Import order: stdlib → third-party → local (ruff compliant)
- ✓ No excessive line length
- ✓ Passes `make lint` without issues

## Verification Checklist
- [x] `uv run pytest tests/test_schemas.py` passes (6/6 tests)
- [x] Full test suite passes (8/8 tests, no network calls)
- [x] `make lint` passes (ruff check + format)
- [x] No new test requires network or GEE credentials
- [x] All schemas match brief specification
- [x] Campaign validation works as specified
- [x] NDVI rounding applied correctly
