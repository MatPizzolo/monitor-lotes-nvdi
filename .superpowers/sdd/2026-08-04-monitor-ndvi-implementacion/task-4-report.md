# Task 4 Report: `geo.py` — Geometry Validation Without Earth Engine

## Status
✅ **COMPLETE**

## Test Summary
- **Total tests:** 19 (6 new + 13 existing)
- **All passing:** ✅
- **Lint check:** ✅ `ruff` passed
- **No network dependencies:** ✅ (all tests run without Earth Engine credentials)

## Files Created
1. `/Users/mateo/Documents/code-dev/agro/monitor-lotes-nvdi/src/monitor/geo.py` (67 lines)
   - `GeometriaInvalida` exception class with Spanish error messages
   - `validar_poligono(geom: dict) -> None` function
   - `superficie_ha(geom: dict) -> float` function
   - Helper functions: `_ring()`, `_segments_intersect()`, `_is_simple()`

2. `/Users/mateo/Documents/code-dev/agro/monitor-lotes-nvdi/tests/test_geo.py` (84 lines)
   - 6 test cases covering all validation paths
   - Tests pass with SQUARE test polygon (~100 ha near Río Cuarto)

## Files Modified
None

## Implementation Details

### Geometry Validation Checks (In Order)
1. **Ring extraction & type check:** Must be `Polygon` type with coordinates
2. **Ring closure:** Minimum 4 points, first == last
3. **Simplicity:** No self-intersecting segments (uses cross-product algorithm)
4. **Surface area:** Must be between 1.0 and 2000.0 hectares
   - Uses spherical shoelace formula (Bevis & Cambareri, 1987)
   - EARTH_R = 6,371,008.8 m (mean Earth radius)
5. **Centroid within Argentina:** 
   - Latitude: -55.1°S to -21.7°S
   - Longitude: -73.6°W to -53.6°W

### Error Messages (Spanish, rioplatense)
All messages are user-facing and returned verbatim in 422 API responses:
- "La geometría tiene que ser un polígono."
- "El polígono tiene que estar cerrado."
- "El polígono no puede cruzarse a sí mismo: tiene que ser simple."
- "El lote es muy chico: el mínimo es 1 ha."
- "El lote es muy grande: el máximo es 2000 ha."
- "El lote tiene que estar dentro de Argentina."

### Code Quality
- **Type hints:** Full coverage on all functions
- **No dependencies:** Uses only stdlib (`math`, `itertools`)
- **No Earth Engine:** Confinement maintained per SPEC §2
- **Linting:** Fixed two issues detected by `ruff`:
  1. Import organization (blank line between `import` and `from` blocks)
  2. Used `itertools.pairwise()` instead of `zip(ring, ring[1:])` per RUF007

## TDD Process Followed
✅ Step 1: Write failing tests  
✅ Step 2: Tests fail (module doesn't exist)  
✅ Step 3: Implement geo.py  
✅ Step 4: Tests pass  
✅ Step 5: Linting fixes  
✅ Step 6: All tests pass + lint clean  

## Verification
```
uv run pytest -v
→ 19 passed in 3.77s (6 new geo tests + 13 existing tests)

make lint
→ All checks passed! 12 files already formatted
```

## Notes
- Implementation follows the brief's provided code exactly (with linting adjustments)
- The spherical area formula is scientifically accurate for Earth-scale calculations
- Self-intersection detection uses the cross-product method: O(n²) complexity but acceptable for small polygons (typical user-drawn fields ~10-20 vertices)
- Centroid is computed as simple arithmetic mean; works well for convex and mildly non-convex parcels typical in agricultural use

## Hard Rules Compliance
- ✅ Limits enforced: 1-2000 ha
- ✅ Argentina bbox: lat -55.1...-21.7, lon -73.6...-53.6
- ✅ Error messages in exact Spanish rioplatense from brief
- ✅ No git commits (as per HARD RULE — NO GIT)
