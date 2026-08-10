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
