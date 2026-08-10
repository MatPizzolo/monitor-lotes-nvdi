### Task 14: Pulido — copy es-AR, accesibilidad, presupuesto de peso

**Files:**
- Modify: `frontend/app/page.tsx`, `frontend/app/layout.tsx`, `frontend/app/globals.css`

- [ ] **Step 1:** Pasada de copy contra `docs/DOMINIO.md → Cómo hablar de esto`: voseo en todos los strings ("Elegí", "Dibujá", "Probá de nuevo"), eje "verde del lote", nunca "es trigo" — siempre "probable". Pie de página con la atribución obligatoria: "Contiene datos Copernicus Sentinel modificados (2017-2026)" + nota "La anotación de doble cultivo es una heurística sobre la forma de la curva, no un clasificador."
- [ ] **Step 2:** Accesibilidad base (README §requisitos): foco visible (`focus-visible:ring-2` en botones/selects), contraste AA (verificar el verde `#15803d` sobre blanco = 4.7:1 ✓), `@media (prefers-reduced-motion: reduce)` en `globals.css` desactivando transiciones.
- [ ] **Step 3:** Presupuesto: `npm run build` y sumar "First Load JS" de la ruta `/` + CSS + `lotes.geojson`. Debe dar **< 500 KB transferidos** (gz). Si se pasa: revisar que Leaflet/uPlot/draw estén en chunks lazy y que no se importe nada de más. Registrar el número real en el commit message.
- [ ] **Step 4:** Verificación en viewport 390 px con throttling Slow 4G (DevTools): LCP < 2.5 s con la lista precomputada. Documentar el valor medido.
- [ ] **Step 5:** Commit: `polish: rioplatense copy, a11y, weight budget verified at NNN KB`.

---

