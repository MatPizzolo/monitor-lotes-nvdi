export type Etiqueta = "cereal-invierno" | "cultivo-primera" | "cultivo-segunda";

export interface Punto { fecha: string; ndvi: number; sd: number; pixeles: number }
export interface Pico {
  fecha: string; ndvi: number; prominencia: number;
  etiqueta: Etiqueta; observaciones: number;
}
export interface Fenologia { picos: Pico[]; doble_cultivo: boolean }
export interface Campana {
  campana: string; puntos: Punto[]; fenologia: Fenologia;
  relato?: string; comparativa?: string | null;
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
export type LoteFeature = GeoJSON.Feature<GeoJSON.Polygon, LoteProps>;
