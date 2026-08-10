### Task 9: Scaffold del frontend Next.js + copia de datos + tipos

**Files:**
- Create: `frontend/` (create-next-app), `frontend/scripts/copy-data.mjs`, `frontend/lib/types.ts`, `frontend/lib/campanas.ts`, `frontend/lib/api.ts`
- Modify: `frontend/package.json`, `frontend/app/layout.tsx`, `frontend/app/globals.css`

**Interfaces:**
- Produces (los usan Tasks 10-14):
  - Tipos TS: `Punto`, `Pico`, `Etiqueta`, `Fenologia`, `Campana`, `Serie`, `LoteProps`, `LoteFeature` (espejo exacto del JSON de DATOS.md §1)
  - `lib/campanas.ts`: `ETIQUETAS: Record<Etiqueta, string>`, `campanasDisponibles(serie: Serie): string[]`
  - `lib/api.ts`: `fetchLotes(): Promise<GeoJSON.FeatureCollection>` (de `/data/lotes.geojson`), `fetchSerie(id: string): Promise<Serie>` (de `/data/series/{id}.json`), `postSerie(geometria, campanas)` contra `NEXT_PUBLIC_API_URL`

- [ ] **Step 1:** Scaffold:

```bash
npx create-next-app@latest frontend --ts --tailwind --app --no-src-dir \
  --import-alias "@/*" --use-npm --eslint
cd frontend && npm i leaflet uplot && npm i -D @types/leaflet
```

- [ ] **Step 2:** `frontend/scripts/copy-data.mjs`:

```js
// Copies repo data into the build. The repo files are the single source of
// truth; public/data is a build artifact (gitignored).
import { cpSync, existsSync, mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";

const root = join(import.meta.dirname, "..", "..");
const out = join(import.meta.dirname, "..", "public", "data");
mkdirSync(join(out, "series"), { recursive: true });

const lotes = join(root, "data", "lotes.geojson");
if (existsSync(lotes)) {
  cpSync(lotes, join(out, "lotes.geojson"));
} else {
  // TODO: real geometries pending (drawn by Mateo). Never invent them.
  writeFileSync(join(out, "lotes.geojson"), JSON.stringify({ type: "FeatureCollection", features: [] }));
  console.warn("⚠ data/lotes.geojson no existe: se empaqueta una lista vacía");
}
const series = join(root, "data", "series");
if (existsSync(series)) cpSync(series, join(out, "series"), { recursive: true });
```

En `package.json`: `"predev": "node scripts/copy-data.mjs"`, `"prebuild": "node scripts/copy-data.mjs"`.

- [ ] **Step 3:** `frontend/lib/types.ts`:

```ts
export type Etiqueta = "cereal-invierno" | "cultivo-primera" | "cultivo-segunda";

export interface Punto { fecha: string; ndvi: number; sd: number; pixeles: number }
export interface Pico {
  fecha: string; ndvi: number; prominencia: number;
  etiqueta: Etiqueta; observaciones: number;
}
export interface Fenologia { picos: Pico[]; doble_cultivo: boolean }
export interface Campana {
  campana: string; puntos: Punto[]; fenologia: Fenologia;
  borde_no_recortado?: boolean;
}
export interface Serie {
  esquema: number; lote_id: string | null; generado_en: string;
  pipeline: Record<string, string | number>; campanas: Campana[];
}
export interface LoteProps {
  id: string; nombre: string; localidad: string; provincia: string;
  region: "sur-cordoba" | "zona-nucleo"; superficie_ha: number;
  cultivo_tipico: string; notas_demo: string;
}
```

`frontend/lib/campanas.ts`:

```ts
import type { Etiqueta, Serie } from "./types";

// User-facing copy: always "probable", never certainty (honestidad del método)
export const ETIQUETAS: Record<Etiqueta, string> = {
  "cereal-invierno": "Probable trigo o cebada",
  "cultivo-primera": "Cultivo de primera",
  "cultivo-segunda": "Probable soja de segunda",
};

export function campanasDisponibles(serie: Serie): string[] {
  return serie.campanas.map((c) => c.campana);
}
```

`frontend/lib/api.ts`:

```ts
import type { Serie } from "./types";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";

export async function fetchLotes(): Promise<GeoJSON.FeatureCollection> {
  const r = await fetch("/data/lotes.geojson");
  return r.json();
}

export async function fetchSerie(id: string): Promise<Serie> {
  const r = await fetch(`/data/series/${id}.json`);
  if (!r.ok) throw new Error(`No encontramos la serie del lote ${id}`);
  return r.json();
}

export async function postSerie(
  geometria: GeoJSON.Polygon, campanas: string[],
): Promise<Serie> {
  if (!API) throw new Error("El cálculo en vivo no está configurado.");
  const r = await fetch(`${API}/serie`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ geometria, campanas }),
  });
  if (!r.ok) {
    const body = await r.json().catch(() => null);
    throw new Error(body?.detail ?? "No pudimos calcular la serie. Probá de nuevo.");
  }
  return r.json();
}
```

- [ ] **Step 4:** `layout.tsx`: `<html lang="es">`, metadata `title: "Monitor NDVI de Lotes"`, description es-AR. Purga de la home de ejemplo de create-next-app.
- [ ] **Step 5:** `npm run build` → OK con warning de lista vacía. `npm run lint` limpio.
- [ ] **Step 6:** Commit: `feat: nextjs scaffold, data bundling and typed contract`.

---

