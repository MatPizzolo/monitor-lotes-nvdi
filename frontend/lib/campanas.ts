import type { Etiqueta, Serie } from "./types";

// User-facing copy: always "probable", never certainty (honestidad del método)
export const ETIQUETAS: Record<Etiqueta, string> = {
  "cereal-invierno": "Probable trigo o cebada",
  "cultivo-primera": "Cultivo de primera",
  "cultivo-segunda": "Probable soja de segunda o maíz tardío",
};

export function campanasDisponibles(serie: Serie): string[] {
  return serie.campanas.map((c) => c.campana);
}

// Campaña = 1 jul → 30 jun (global constraint). Se usa como default para el dibujo
// en vivo cuando todavía no hay ningún lote de referencia elegido.
export function campanaActual(ahora: Date = new Date()): string {
  const inicioJulio = 6; // getUTCMonth() es 0-indexado: 6 = julio
  const anioInicio = ahora.getUTCMonth() >= inicioJulio
    ? ahora.getUTCFullYear()
    : ahora.getUTCFullYear() - 1;
  const finCorto = (anioInicio + 1) % 100;
  return `${anioInicio}/${String(finCorto).padStart(2, "0")}`;
}
