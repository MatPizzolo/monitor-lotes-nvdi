### Task 10: Gráfico de serie con uPlot (banda de desvío + picos anotados)

**Files:**
- Create: `frontend/components/SerieChart.tsx`
- Modify: `frontend/app/page.tsx`

**Interfaces:**
- Consumes: tipos de Task 9.
- Produces: `<SerieChart campanas={Campana[]} />` — client component. Con 1 campaña: línea NDVI + banda `ndvi±sd` + marcadores de picos con su etiqueta de `ETIQUETAS`. Con 2: dos líneas superpuestas sobre eje "día de campaña" (0–365 desde el 1 jul), sin banda. Eje Y rotulado **"verde del lote"** con "NDVI" en subtítulo chico (SPEC §1).

- [ ] **Step 1:** `SerieChart.tsx` (client, uPlot directo — sin wrapper de terceros):

```tsx
"use client";

import { useEffect, useRef } from "react";
import uPlot from "uplot";
import "uplot/dist/uPlot.min.css";
import { ETIQUETAS } from "@/lib/campanas";
import type { Campana } from "@/lib/types";

function diaDeCampana(fecha: string, campana: string): number {
  const start = Date.UTC(parseInt(campana.slice(0, 4)), 6, 1); // July 1st
  return (Date.parse(fecha) - start) / 86_400_000;
}

const COLORES = ["#15803d", "#b45309"]; // green: selected, amber: comparison

export default function SerieChart({ campanas }: { campanas: Campana[] }) {
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!ref.current || campanas.length === 0) return;
    const x = campanas[0].puntos.map((p) => diaDeCampana(p.fecha, campanas[0].campana));
    const data: uPlot.AlignedData = [
      x,
      campanas[0].puntos.map((p) => p.ndvi),
      ...(campanas.length === 1
        ? [
            campanas[0].puntos.map((p) => p.ndvi + p.sd),
            campanas[0].puntos.map((p) => Math.max(0, p.ndvi - p.sd)),
          ]
        : []),
    ];
    // second campaign gets its own x, aligned by día de campaña via join
    let joined = data;
    let series2: uPlot.Series[] = [];
    if (campanas[1]) {
      const x2 = campanas[1].puntos.map((p) => diaDeCampana(p.fecha, campanas[1].campana));
      joined = uPlot.join([
        [x, data[1] as number[]],
        [x2, campanas[1].puntos.map((p) => p.ndvi)],
      ]) as uPlot.AlignedData;
      series2 = [{ label: campanas[1].campana, stroke: COLORES[1], width: 2 }];
    }

    const bands: uPlot.Band[] =
      campanas.length === 1 ? [{ series: [2, 3], fill: "rgba(21,128,61,0.12)" }] : [];

    const plot = new uPlot(
      {
        width: ref.current.clientWidth,
        height: 280,
        padding: [12, 8, 0, 0],
        bands,
        scales: { x: { time: false }, y: { range: [0, 1] } },
        axes: [
          {
            label: "campaña (jul → jun)",
            values: (_u, ticks) =>
              ticks.map((d) => {
                const meses = ["jul", "ago", "sep", "oct", "nov", "dic", "ene", "feb", "mar", "abr", "may", "jun"];
                return meses[Math.floor(d / 30.4) % 12] ?? "";
              }),
          },
          { label: "verde del lote (NDVI)" },
        ],
        series: [
          {},
          { label: campanas[0].campana, stroke: COLORES[0], width: 2 },
          ...(campanas.length === 1
            ? [
                { show: true, stroke: "transparent" },
                { show: true, stroke: "transparent" },
              ]
            : series2),
        ],
        hooks: {
          drawClear: [
            (u) => {
              // annotate detected peaks: honest label, "probable", never species certainty
              const ctx = u.ctx;
              for (const pico of campanas[0].fenologia.picos) {
                const dx = diaDeCampana(pico.fecha, campanas[0].campana);
                const cx = u.valToPos(dx, "x", true);
                const cy = u.valToPos(pico.ndvi, "y", true);
                ctx.save();
                ctx.fillStyle = "#166534";
                ctx.beginPath();
                ctx.arc(cx, cy, 5, 0, Math.PI * 2);
                ctx.fill();
                ctx.font = "12px system-ui";
                ctx.fillText(ETIQUETAS[pico.etiqueta], cx + 8, cy - 8);
                ctx.restore();
              }
            },
          ],
        },
      },
      joined,
      ref.current,
    );
    return () => plot.destroy();
  }, [campanas]);

  if (campanas.length === 0) return null;
  return <div ref={ref} className="w-full" role="img" aria-label="Curva de verde del lote por campaña" />;
}
```

- [ ] **Step 2:** En `app/page.tsx` (client component por ahora), estado mínimo: carga `fetchLotes()`, si está vacío muestra el estado TODO:

```tsx
"use client";

import dynamic from "next/dynamic";
import { useEffect, useState } from "react";
import { fetchLotes, fetchSerie } from "@/lib/api";
import type { LoteProps, Serie } from "@/lib/types";

const SerieChart = dynamic(() => import("@/components/SerieChart"), { ssr: false });

export default function Home() {
  const [lotes, setLotes] = useState<GeoJSON.Feature[]>([]);
  const [serie, setSerie] = useState<Serie | null>(null);
  const [campana, setCampana] = useState<string>("");

  useEffect(() => {
    fetchLotes().then((fc) => setLotes(fc.features));
  }, []);

  async function elegirLote(id: string) {
    const s = await fetchSerie(id);
    setSerie(s);
    setCampana(s.campanas.at(-1)?.campana ?? "");
  }

  const seleccionada = serie?.campanas.filter((c) => c.campana === campana) ?? [];

  return (
    <main className="mx-auto max-w-3xl p-4 space-y-4">
      <h1 className="text-xl font-bold">Monitor NDVI de Lotes</h1>
      {lotes.length === 0 ? (
        <p className="text-neutral-600">
          Todavía no hay lotes de referencia cargados. {/* TODO: geometrías reales de Mateo */}
        </p>
      ) : (
        <div className="flex flex-wrap gap-2">
          <select
            aria-label="Elegí un lote"
            className="rounded border p-2"
            onChange={(e) => e.target.value && elegirLote(e.target.value)}
            defaultValue=""
          >
            <option value="" disabled>Elegí un lote</option>
            {lotes.map((f) => {
              const p = f.properties as unknown as LoteProps;
              return <option key={p.id} value={p.id}>{p.nombre} — {p.localidad}</option>;
            })}
          </select>
          {serie && (
            <select
              aria-label="Elegí una campaña"
              className="rounded border p-2"
              value={campana}
              onChange={(e) => setCampana(e.target.value)}
            >
              {serie.campanas.map((c) => <option key={c.campana}>{c.campana}</option>)}
            </select>
          )}
        </div>
      )}
      {seleccionada.length > 0 && <SerieChart campanas={seleccionada} />}
      {seleccionada[0]?.fenologia.doble_cultivo && (
        <p className="text-sm text-green-800">
          Esta campaña muestra el patrón de doble cultivo: dos picos en la misma campaña.
        </p>
      )}
    </main>
  );
}
```

- [ ] **Step 3:** Verificar con datos: copiar temporalmente `tests/fixtures/data/` a `data/` **NO** — en cambio, correr `npm run dev` y probar con `frontend/public/data/` poblado a mano desde los fixtures del backend (`cp -r tests/fixtures/data/* frontend/public/data/`), que no toca `data/` del repo. La curva se ve, el selector anda. Borrar la copia manual después (el `predev` la pisa igual).
- [ ] **Step 4:** `npm run build && npm run lint` → OK. Commit: `feat: serie chart with sd band and peak annotations`.

---

