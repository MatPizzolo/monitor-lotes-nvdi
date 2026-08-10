### Task 11: Mapa Leaflet con lotes y basemap satelital

**Files:**
- Create: `frontend/components/LoteMap.tsx`
- Modify: `frontend/app/page.tsx`

**Interfaces:**
- Consumes: `fetchLotes` (Task 9).
- Produces: `<LoteMap lotes={GeoJSON.Feature[]} seleccionado={string | null} onSelect={(id: string) => void} />` — client component con `dynamic import` (`ssr: false`). Basemap Esri World Imagery con atribución visible + leyenda Copernicus (DATOS.md §3). Centro inicial: Río Cuarto `[-33.13, -64.35]`, zoom 11.

- [ ] **Step 1:** `LoteMap.tsx`:

```tsx
"use client";

import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { useEffect, useRef } from "react";

const RIO_CUARTO: L.LatLngExpression = [-33.13, -64.35];

export default function LoteMap({
  lotes, seleccionado, onSelect,
}: {
  lotes: GeoJSON.Feature[];
  seleccionado: string | null;
  onSelect: (id: string) => void;
}) {
  const div = useRef<HTMLDivElement>(null);
  const map = useRef<L.Map | null>(null);
  const layer = useRef<L.GeoJSON | null>(null);

  useEffect(() => {
    if (!div.current || map.current) return;
    map.current = L.map(div.current, { attributionControl: true }).setView(RIO_CUARTO, 11);
    L.tileLayer(
      "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
      {
        maxZoom: 17,
        // TODO: verificar términos del proveedor antes de publicar (DATOS.md §3)
        attribution:
          "Imágenes © Esri · Contiene datos Copernicus Sentinel modificados (2017-2026)",
      },
    ).addTo(map.current);
    return () => { map.current?.remove(); map.current = null; };
  }, []);

  useEffect(() => {
    if (!map.current) return;
    layer.current?.remove();
    layer.current = L.geoJSON({ type: "FeatureCollection", features: lotes } as GeoJSON.FeatureCollection, {
      style: (f) => ({
        color: f?.properties?.id === seleccionado ? "#facc15" : "#22c55e",
        weight: 2,
        fillOpacity: 0.1,
      }),
      onEachFeature: (f, l) => l.on("click", () => onSelect(f.properties.id)),
    }).addTo(map.current);
    if (lotes.length > 0 && !seleccionado) {
      map.current.fitBounds(layer.current.getBounds(), { padding: [20, 20] });
    }
  }, [lotes, seleccionado, onSelect]);

  return <div ref={div} className="h-64 w-full rounded md:h-80" aria-label="Mapa de lotes de referencia" />;
}
```

- [ ] **Step 2:** En `page.tsx`: `const LoteMap = dynamic(() => import("@/components/LoteMap"), { ssr: false })`, renderizarlo arriba del selector, pasar `seleccionado` (estado nuevo `loteId`) y `onSelect={elegirLote}` (que ahora también setea `loteId`). Orden de pantalla según SPEC §6: mapa → selectores → gráfico.
- [ ] **Step 3:** Prueba manual con datos de fixtures (mismo procedimiento de Task 10 Step 3): el lote aparece sobre el satelital, tocarlo carga la curva, el seleccionado se pinta amarillo.
- [ ] **Step 4:** `npm run build && npm run lint` → OK. Commit: `feat: leaflet map with satellite basemap and lot selection`.

---

