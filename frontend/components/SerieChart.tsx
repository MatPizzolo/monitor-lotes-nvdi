"use client";

import { useEffect, useRef } from "react";
import uPlot from "uplot";
import "uplot/dist/uPlot.min.css";
import { diaDeCampana, ETIQUETAS } from "@/lib/campanas";
import type { Campana } from "@/lib/types";

const COLORES = ["#15803d", "#b45309"]; // green: selected, amber: comparison

// Qualitative NDVI bands (DOMINIO.md): illustrative thresholds, not a classification
const FRANJAS = [
  { desde: 0, hasta: 0.2, fill: "rgba(168,162,158,0.10)", texto: "suelo desnudo" },
  { desde: 0.2, hasta: 0.5, fill: "rgba(132,204,22,0.08)", texto: "cultivo creciendo" },
  { desde: 0.5, hasta: 1, fill: "rgba(21,128,61,0.08)", texto: "pleno vigor" },
] as const;

function interp(x: number, xs: number[], ys: number[]): number | null {
  if (xs.length === 0 || x < xs[0] || x > xs[xs.length - 1]) return null;
  for (let i = 1; i < xs.length; i++) {
    if (x <= xs[i]) {
      const t = (x - xs[i - 1]) / (xs[i] - xs[i - 1] || 1);
      return ys[i - 1] + t * (ys[i] - ys[i - 1]);
    }
  }
  return null;
}

// Min–max range of the lote's other campaigns, on a 10-day grid aligned by
// campaign day. NaN where fewer than 2 campaigns have data (gap in the band).
function envolvente(historico: Campana[]): { xs: number[]; min: number[]; max: number[] } | null {
  if (historico.length < 2) return null;
  const xs = Array.from({ length: 37 }, (_, i) => i * 10);
  const porCampana = historico.map((c) => {
    const dx = c.puntos.map((p) => diaDeCampana(p.fecha, c.campana));
    const dy = c.puntos.map((p) => p.ndvi);
    return xs.map((x) => interp(x, dx, dy));
  });
  const min: number[] = [];
  const max: number[] = [];
  xs.forEach((_, i) => {
    const vals = porCampana.map((s) => s[i]).filter((v): v is number => v !== null);
    if (vals.length >= 2) {
      min.push(Math.min(...vals));
      max.push(Math.max(...vals));
    } else {
      min.push(NaN);
      max.push(NaN);
    }
  });
  return { xs, min, max };
}

export default function SerieChart({
  campanas,
  historico = [],
}: {
  campanas: Campana[];
  historico?: Campana[];
}) {
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!ref.current || campanas.length === 0) return;
    const env = envolvente(historico);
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
                ctx.font = `${Math.round(12 * uPlot.pxRatio)}px system-ui`;
                ctx.textAlign = "right";
                ctx.fillText(
                  fr.texto,
                  u.bbox.left + u.bbox.width - 6 * uPlot.pxRatio,
                  yBot - 6 * uPlot.pxRatio,
                );
              }
              ctx.restore();
            },
            (u) => {
              if (!env) return;
              const ctx = u.ctx;
              ctx.save();
              ctx.beginPath();
              ctx.rect(u.bbox.left, u.bbox.top, u.bbox.width, u.bbox.height);
              ctx.clip();
              ctx.fillStyle = "rgba(120,113,108,0.18)";
              let i = 0;
              while (i < env.xs.length) {
                while (i < env.xs.length && Number.isNaN(env.min[i])) i++;
                const start = i;
                while (i < env.xs.length && !Number.isNaN(env.min[i])) i++;
                if (i - start >= 2) {
                  ctx.beginPath();
                  for (let j = start; j < i; j++) {
                    const px = u.valToPos(env.xs[j], "x", true);
                    const py = u.valToPos(env.max[j], "y", true);
                    if (j === start) ctx.moveTo(px, py);
                    else ctx.lineTo(px, py);
                  }
                  for (let j = i - 1; j >= start; j--) {
                    ctx.lineTo(u.valToPos(env.xs[j], "x", true), u.valToPos(env.min[j], "y", true));
                  }
                  ctx.closePath();
                  ctx.fill();
                }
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
                ctx.arc(cx, cy, 5 * uPlot.pxRatio, 0, Math.PI * 2);
                ctx.fill();
                ctx.font = `${Math.round(12 * uPlot.pxRatio)}px system-ui`;
                ctx.fillText(ETIQUETAS[pico.etiqueta], cx + 8 * uPlot.pxRatio, cy - 8 * uPlot.pxRatio);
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
  }, [campanas, historico]);

  if (campanas.length === 0) return null;
  return (
    <div className="space-y-1">
      <div ref={ref} className="w-full" role="img" aria-label="Curva de verde del lote por campaña" />
      {historico.length >= 2 && (
        <p className="text-xs text-neutral-500">
          La banda gris es el rango de las otras campañas de este lote.
        </p>
      )}
    </div>
  );
}
