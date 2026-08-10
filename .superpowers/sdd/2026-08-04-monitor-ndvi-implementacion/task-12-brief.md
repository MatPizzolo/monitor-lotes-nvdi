### Task 12: Comparación de campañas

**Files:**
- Modify: `frontend/app/page.tsx`

**Interfaces:**
- Consumes: `SerieChart` ya acepta `campanas: Campana[]` con 2 elementos (Task 10).
- Produces: botón "Comparar campañas" que muestra un segundo `<select>`; al elegir, `SerieChart` recibe `[seleccionada, comparada]` superpuestas (misma escala "día de campaña"). Botón "Dejar de comparar" vuelve a una. La 22/23 contra una normal es la comparación que más habla (README) — el segundo select defaultea a "2022/23" si existe y no es la seleccionada.

- [ ] **Step 1:** Estado `compararCon: string | null`. UI:

```tsx
{serie && !compararCon && (
  <button
    className="rounded border px-3 py-2 text-sm"
    onClick={() => {
      const otra = serie.campanas.find((c) => c.campana === "2022/23" && c.campana !== campana)
        ?? serie.campanas.find((c) => c.campana !== campana);
      if (otra) setCompararCon(otra.campana);
    }}
  >
    Comparar campañas
  </button>
)}
{compararCon && (
  <div className="flex items-center gap-2">
    <select aria-label="Campaña a comparar" className="rounded border p-2" value={compararCon}
      onChange={(e) => setCompararCon(e.target.value)}>
      {serie!.campanas.filter((c) => c.campana !== campana)
        .map((c) => <option key={c.campana}>{c.campana}</option>)}
    </select>
    <button className="text-sm underline" onClick={() => setCompararCon(null)}>
      Dejar de comparar
    </button>
  </div>
)}
```

y el dato al gráfico: `const paraGrafico = [...seleccionada, ...(compararCon ? serie!.campanas.filter(c => c.campana === compararCon) : [])]`.

- [ ] **Step 2:** Al cambiar de lote o de campaña principal, resetear `compararCon` a `null` (evita comparar campañas de lotes distintos).
- [ ] **Step 3:** Prueba manual: 2022/23 contra 2023/24 superpuestas, una sola escala, leyenda con ambas campañas. `npm run build` OK. Commit: `feat: campaign comparison overlay`.

---

