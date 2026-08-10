"use client";

import { useEffect, useRef } from "react";
import uPlot from "uplot";
import "uplot/dist/uPlot.min.css";
import { ETIQUETAS } from "@/lib/campanas";
import type { Campana } from "@/lib/types";

function diaDeCampana(fecha: string, campana: string): number {
  const start = Date.UTC(parseInt(campana.slice(0, 4)), 6, 1); // July 1st
  return (Date.parse(fecha) - start) / 86_400_000;
}

const COLORES = ["#15803d", "#b45309"]; // green: selected, amber: comparison

// Qualitative NDVI bands (DOMINIO.md): illustrative thresholds, not a classification
const FRANJAS = [
  { desde: 0, hasta: 0.2, fill: "rgba(168,162,158,0.10)", texto: "suelo desnudo" },
  { desde: 0.2, hasta: 0.5, fill: "rgba(132,204,22,0.08)", texto: "cultivo creciendo" },
  { desde: 0.5, hasta: 1, fill: "rgba(21,128,61,0.08)", texto: "pleno vigor" },
] as const;

export default function SerieChart({ campanas }: { campanas: Campana[] }) {
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!ref.current || campanas.length === 0) return;
    const x = campanas[0].puntos.map((p) => diaDeCampana(p.fecha, campanas[0].campana));
    const data: uPlot.AlignedData = [
      x,
      campanas[0].puntos.map((p) => p.ndvi),
      ...(campanas.length === 1
        ? [
            campanas[0].puntos.map((p) => p.ndvi + p.sd),
            campanas[0].puntos.map((p) => Math.max(0, p.ndvi - p.sd)),
          ]
        : []),
    ];
    // second campaign gets its own x, aligned by día de campaña via join
    let joined: uPlot.AlignedData = data;
    let series2: uPlot.Series[] = [];
    if (campanas[1]) {
      const x2 = campanas[1].puntos.map((p) => diaDeCampana(p.fecha, campanas[1].campana));
      joined = uPlot.join([
        [x, data[1] as number[]],
        [x2, campanas[1].puntos.map((p) => p.ndvi)],
      ]) as uPlot.AlignedData;
      series2 = [{ label: campanas[1].campana, stroke: COLORES[1], width: 2 }];
    }

    const bands: uPlot.Band[] =
      campanas.length === 1 ? [{ series: [2, 3], fill: "rgba(21,128,61,0.12)" }] : [];

    const plot = new uPlot(
      {
        width: ref.current.clientWidth,
        height: 280,
        padding: [12, 8, 0, 0],
        bands,
        scales: { x: { time: false }, y: { range: [0, 1] } },
        axes: [
          {
            label: "campaña (jul → jun)",
            values: (_u, ticks) =>
              ticks.map((d) => {
                const meses = ["jul", "ago", "sep", "oct", "nov", "dic", "ene", "feb", "mar", "abr", "may", "jun"];
                return meses[Math.floor(d / 30.4) % 12] ?? "";
              }),
          },
          { label: "verde del lote (NDVI)" },
        ],
        series: [
          {},
          { label: campanas[0].campana, stroke: COLORES[0], width: 2 },
          ...(campanas.length === 1
            ? [
                { show: true, stroke: "transparent" },
                { show: true, stroke: "transparent" },
              ]
            : series2),
        ],
        hooks: {
          drawClear: [
            (u) => {
              const ctx = u.ctx;
              ctx.save();
              for (const fr of FRANJAS) {
                const yTop = u.valToPos(fr.hasta, "y", true);
                const yBot = u.valToPos(fr.desde, "y", true);
                ctx.fillStyle = fr.fill;
                ctx.fillRect(u.bbox.left, yTop, u.bbox.width, yBot - yTop);
                ctx.fillStyle = "#78716c";
                ctx.font = "12px system-ui";
                ctx.textAlign = "right";
                ctx.fillText(fr.texto, u.bbox.left + u.bbox.width - 6, yBot - 6);
              }
              ctx.restore();
            },
          ],
          draw: [
            (u) => {
              // annotate detected peaks: honest label, "probable", never species certainty
              const ctx = u.ctx;
              for (const pico of campanas[0].fenologia.picos) {
                const dx = diaDeCampana(pico.fecha, campanas[0].campana);
                const cx = u.valToPos(dx, "x", true);
                const cy = u.valToPos(pico.ndvi, "y", true);
                ctx.save();
                ctx.fillStyle = "#166534";
                ctx.beginPath();
                ctx.arc(cx, cy, 5, 0, Math.PI * 2);
                ctx.fill();
                ctx.font = "12px system-ui";
                ctx.fillText(ETIQUETAS[pico.etiqueta], cx + 8, cy - 8);
                ctx.restore();
              }
            },
          ],
        },
      },
      joined,
      ref.current,
    );
    return () => plot.destroy();
  }, [campanas]);

  if (campanas.length === 0) return null;
  return <div ref={ref} className="w-full" role="img" aria-label="Curva de verde del lote por campaña" />;
}
