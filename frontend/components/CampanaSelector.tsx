"use client";

import { diaDeCampana } from "@/lib/campanas";
import type { Campana } from "@/lib/types";

const FOCUS =
  "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-green-700 focus-visible:ring-offset-2";

function Sparkline({ c }: { c: Campana }) {
  const W = 72;
  const H = 28;
  const pts = c.puntos
    .map((p) => {
      const x = (diaDeCampana(p.fecha, c.campana) / 365) * W;
      const y = H - Math.min(1, Math.max(0, p.ndvi)) * H;
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(" ");
  return (
    <svg width={W} height={H} aria-hidden="true" className="text-green-800">
      <polyline points={pts} fill="none" stroke="currentColor" strokeWidth="1.5" />
    </svg>
  );
}

export default function CampanaSelector({
  campanas,
  seleccionada,
  onSelect,
}: {
  campanas: Campana[];
  seleccionada: string;
  onSelect: (campana: string) => void;
}) {
  return (
    <div role="group" aria-label="Elegí una campaña" className="flex gap-2 overflow-x-auto pb-1">
      {campanas.map((c) => (
        <button
          key={c.campana}
          aria-pressed={c.campana === seleccionada}
          aria-label={`Campaña ${c.campana}${c.fenologia.doble_cultivo ? ", doble cultivo" : ""}`}
          onClick={() => onSelect(c.campana)}
          className={`shrink-0 rounded border px-2 py-1 text-xs ${FOCUS} ${
            c.campana === seleccionada ? "border-green-700 bg-green-50" : "border-neutral-300"
          }`}
        >
          <Sparkline c={c} />
          <span className="flex items-center justify-center gap-1">
            {c.campana}
            {c.fenologia.doble_cultivo && (
              <span className="h-1.5 w-1.5 rounded-full bg-green-700" title="Doble cultivo" />
            )}
          </span>
        </button>
      ))}
    </div>
  );
}
