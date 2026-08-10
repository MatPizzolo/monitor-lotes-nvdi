### Task 13: Dibujo en vivo contra la API

**Files:**
- Create: `frontend/components/DrawTool.tsx`
- Modify: `frontend/components/LoteMap.tsx`, `frontend/app/page.tsx`
- `npm i leaflet-draw && npm i -D @types/leaflet-draw`

**Interfaces:**
- Consumes: `postSerie` (Task 9), mapa de Task 11.
- Produces: botón "Dibujar mi lote" que carga `DrawTool` por `dynamic import` **recién al tocarlo** (SPEC §6: bajo demanda). Al cerrar el polígono: `postSerie(geom, [campanaActual])`, spinner con texto "Calculando contra el satélite… puede tardar unos segundos", errores 422/503 mostrados tal cual (`detail` viene en español del backend).

- [ ] **Step 1:** `DrawTool.tsx`:

```tsx
"use client";

import L from "leaflet";
import "leaflet-draw";
import "leaflet-draw/dist/leaflet.draw.css";
import { useEffect } from "react";

export default function DrawTool({
  map, onPolygon,
}: { map: L.Map; onPolygon: (geom: GeoJSON.Polygon) => void }) {
  useEffect(() => {
    const drawn = new L.FeatureGroup().addTo(map);
    const control = new L.Control.Draw({
      draw: {
        polygon: { allowIntersection: false, showArea: true },
        marker: false, circle: false, circlemarker: false, polyline: false, rectangle: false,
      },
      edit: { featureGroup: drawn },
    });
    map.addControl(control);
    const handler = (e: L.LeafletEvent) => {
      const layer = (e as L.DrawEvents.Created).layer as L.Polygon;
      drawn.addLayer(layer);
      onPolygon(layer.toGeoJSON().geometry as GeoJSON.Polygon);
    };
    map.on(L.Draw.Event.CREATED, handler);
    return () => {
      map.off(L.Draw.Event.CREATED, handler);
      map.removeControl(control);
      drawn.remove();
    };
  }, [map, onPolygon]);
  return null;
}
```

- [ ] **Step 2:** `LoteMap` expone el mapa: prop opcional `onMapReady?: (m: L.Map) => void`, llamada tras crear. `page.tsx`: estado `dibujando: boolean`, `mapa: L.Map | null`; el botón "Dibujar mi lote" setea `dibujando=true` y monta `const DrawTool = dynamic(() => import("@/components/DrawTool"), { ssr: false })` solo si `dibujando`. `onPolygon` llama `postSerie` con `try/catch`, estados `cargando` / `error: string | null`; el resultado se setea como `serie` (con `lote_id: null` el título muestra "Tu lote").
- [ ] **Step 3:** Prueba manual de punta a punta con el backend levantado **sin credenciales**: dibujar → error 503 con el mensaje "El cálculo en vivo no está disponible…" visible en la UI. (La prueba con EE real queda para cuando existan credenciales — TODO bloqueante de Mateo.)
- [ ] **Step 4:** `npm run build && npm run lint` → OK. Verificar en el output del build que `leaflet-draw` NO está en el chunk inicial (aparece como chunk aparte). Commit: `feat: on-demand draw tool wired to live API`.

---

