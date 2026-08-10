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

// Day offset inside a campaign (July 1st = 0). Shared by chart and sparklines.
export function diaDeCampana(fecha: string, campana: string): number {
  const start = Date.UTC(parseInt(campana.slice(0, 4)), 6, 1); // July 1st
  return (Date.parse(fecha) - start) / 86_400_000;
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
