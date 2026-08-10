"use client";

import L from "leaflet";
import "leaflet-draw";
import "leaflet-draw/dist/leaflet.draw.css";
import { useEffect } from "react";

// leaflet-draw ships its toolbar copy in English with no built-in i18n; sin esto,
// la única parte de la demo con texto en inglés sería justo el botón que usa el
// productor. Se traduce en voseo rioplatense (docs/DOMINIO.md → Cómo hablar de esto).
// Solo se completan las claves que realmente se muestran (polígono + edición/borrado).
function localizarDrawLocal() {
  const es = L.drawLocal;
  es.draw.toolbar.actions = { title: "Cancelar el dibujo", text: "Cancelar" };
  es.draw.toolbar.finish = { title: "Terminar de dibujar", text: "Terminar" };
  es.draw.toolbar.undo = { title: "Borrar el último punto", text: "Borrar último punto" };
  es.draw.toolbar.buttons.polygon = "Dibujá un polígono";
  es.draw.handlers.polygon.tooltip = {
    start: "Tocá para empezar a marcar tu lote.",
    cont: "Tocá para seguir marcando los bordes.",
    end: "Tocá el primer punto para cerrar el lote.",
  };
  es.draw.handlers.polyline.error = "<strong>Error:</strong> los bordes no pueden cruzarse.";
  es.edit.toolbar.actions.save = { title: "Guardar cambios", text: "Guardar" };
  es.edit.toolbar.actions.cancel = { title: "Cancelar la edición, descarta los cambios", text: "Cancelar" };
  es.edit.toolbar.actions.clearAll = { title: "Borrar todo", text: "Borrar todo" };
  es.edit.toolbar.buttons = {
    edit: "Editar el lote",
    editDisabled: "No hay nada para editar",
    remove: "Borrar el lote",
    removeDisabled: "No hay nada para borrar",
  };
  es.edit.handlers.edit.tooltip = {
    text: "Arrastrá los puntos para ajustar el lote.",
    subtext: "Tocá cancelar para deshacer los cambios.",
  };
  es.edit.handlers.remove.tooltip = { text: "Tocá el lote para borrarlo." };
}

export default function DrawTool({
  map, onPolygon,
}: { map: L.Map; onPolygon: (geom: GeoJSON.Polygon) => void }) {
  useEffect(() => {
    localizarDrawLocal();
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
