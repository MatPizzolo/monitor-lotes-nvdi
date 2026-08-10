"use client";

import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { useEffect, useRef } from "react";

const RIO_CUARTO: L.LatLngExpression = [-33.13, -64.35];

export default function LoteMap({
  lotes, seleccionado, onSelect, onMapReady,
}: {
  lotes: GeoJSON.Feature[];
  seleccionado: string | null;
  onSelect: (id: string) => void;
  onMapReady?: (m: L.Map) => void;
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
    onMapReady?.(map.current);
    return () => { map.current?.remove(); map.current = null; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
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
