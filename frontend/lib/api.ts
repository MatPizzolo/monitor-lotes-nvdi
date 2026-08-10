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
