"use client";

import type L from "leaflet";
import dynamic from "next/dynamic";
import { useCallback, useEffect, useRef, useState } from "react";
import { fetchLotes, fetchSerie, postSerie } from "@/lib/api";
import { campanaActual } from "@/lib/campanas";
import CampanaSelector from "@/components/CampanaSelector";
import type { LoteProps, Serie } from "@/lib/types";

const SerieChart = dynamic(() => import("@/components/SerieChart"), { ssr: false });
const LoteMap = dynamic(() => import("@/components/LoteMap"), { ssr: false });
// Bajo demanda (SPEC §6): el chunk de leaflet-draw solo se pide cuando <DrawTool>
// efectivamente se monta, es decir, cuando el usuario toca "Dibujá tu lote".
const DrawTool = dynamic(() => import("@/components/DrawTool"), { ssr: false });

// A11y (README §requisitos): foco visible en todo control interactivo, con el
// verde de marca (#15803d, 5:1 sobre blanco — supera AA 4.5:1 para texto normal).
const FOCUS =
  "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-green-700 focus-visible:ring-offset-2";

export default function Home() {
  const [lotes, setLotes] = useState<GeoJSON.Feature[]>([]);
  const [serie, setSerie] = useState<Serie | null>(null);
  const [campana, setCampana] = useState<string>("");
  const [loteId, setLoteId] = useState<string | null>(null);
  const [compararCon, setCompararCon] = useState<string | null>(null);
  const [mapa, setMapa] = useState<L.Map | null>(null);
  const [dibujando, setDibujando] = useState(false);
  const [cargando, setCargando] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const loteIdRef = useRef<string | null>(null);
  const campanaRef = useRef(campana);
  const cargandoRef = useRef(false);
  // Monotonic sequence: invalidates in-flight draw requests when the user
  // navigates away (elegirLote) before postSerie resolves — avoids a stale
  // response overwriting newer state (review finding, no AbortController needed).
  const requestSeq = useRef(0);

  useEffect(() => {
    campanaRef.current = campana;
  }, [campana]);

  useEffect(() => {
    cargandoRef.current = cargando;
  }, [cargando]);

  useEffect(() => {
    fetchLotes().then((fc) => setLotes(fc.features));
  }, []);

  const elegirLote = useCallback(async (id: string) => {
    if (loteIdRef.current === id) return;
    loteIdRef.current = id;
    requestSeq.current++; // any draw response still in flight becomes stale
    setDibujando(false);
    setError(null);
    setCompararCon(null);
    setLoteId(id);
    try {
      const s = await fetchSerie(id);
      setSerie(s);
      setCampana(s.campanas.at(-1)?.campana ?? "");
    } catch (e) {
      loteIdRef.current = null; // allow retrying the same lote
      setSerie(null);
      setError(
        e instanceof Error ? e.message : "No pudimos cargar la serie de este lote. Probá de nuevo."
      );
    }
  }, []);

  const onPolygon = useCallback(async (geom: GeoJSON.Polygon) => {
    if (cargandoRef.current) return; // ignore new polygons while one is in flight
    const seq = ++requestSeq.current;
    setCargando(true);
    setError(null);
    try {
      const objetivo = campanaRef.current || campanaActual();
      const resultado = await postSerie(geom, [objetivo]);
      if (seq !== requestSeq.current) return; // stale response — discard
      loteIdRef.current = null;
      setLoteId(null);
      setCompararCon(null);
      setSerie(resultado);
      setCampana(resultado.campanas.at(-1)?.campana ?? objetivo);
      setDibujando(false);
    } catch (e) {
      if (seq === requestSeq.current) {
        setError(e instanceof Error ? e.message : "No pudimos calcular la serie. Probá de nuevo.");
      }
    } finally {
      setCargando(false);
    }
  }, []);

  const loteProps =
    serie && serie.lote_id !== null
      ? (lotes.find((f) => (f.properties as unknown as LoteProps)?.id === serie.lote_id)
          ?.properties as unknown as LoteProps | undefined)
      : undefined;
  const tituloLote = serie
    ? serie.lote_id === null
      ? "Tu lote"
      : (loteProps?.nombre ?? serie.lote_id)
    : null;

  const seleccionada = serie?.campanas.filter((c) => c.campana === campana) ?? [];
  const paraGrafico = [
    ...seleccionada,
    ...(compararCon ? serie!.campanas.filter((c) => c.campana === compararCon) : []),
  ];

  return (
    <>
    <main className="mx-auto w-full max-w-3xl flex-1 p-4 space-y-4">
      <header>
        <h1 className="text-xl font-bold">¿Cómo vino tu lote?</h1>
        <p className="text-xs text-neutral-500">Monitor NDVI · Sentinel-2, campaña por campaña</p>
      </header>
      <LoteMap lotes={lotes} seleccionado={loteId} onSelect={elegirLote} onMapReady={setMapa} />
      <div className="flex flex-wrap items-center gap-2">
        {!dibujando && (
          <button
            className={`rounded border px-3 py-2 text-sm ${FOCUS}`}
            disabled={!mapa || cargando}
            onClick={() => {
              setError(null);
              setDibujando(true);
            }}
          >
            Dibujá tu lote
          </button>
        )}
        {dibujando && !cargando && (
          <>
            <p className="text-sm text-neutral-600">Marcá los vértices de tu lote sobre el mapa.</p>
            <button className={`text-sm underline ${FOCUS}`} onClick={() => setDibujando(false)}>
              Cancelar dibujo
            </button>
          </>
        )}
        {dibujando && mapa && <DrawTool map={mapa} onPolygon={onPolygon} />}
      </div>
      {cargando && (
        <p className="text-sm text-neutral-600">
          Calculando contra el satélite… puede tardar unos segundos
        </p>
      )}
      {error && (
        <p role="alert" className="text-sm text-red-800">
          {error}
        </p>
      )}
      {lotes.length === 0 ? (
        <p className="text-neutral-600">
          Todavía no hay lotes de referencia cargados. {/* TODO: geometrías reales de Mateo */}
        </p>
      ) : (
        <div className="flex flex-wrap gap-2">
          <select
            aria-label="Elegí un lote"
            className={`rounded border p-2 ${FOCUS}`}
            onChange={(e) => e.target.value && elegirLote(e.target.value)}
            value={loteId ?? ""}
          >
            <option value="" disabled>Elegí un lote</option>
            {lotes.map((f) => {
              const p = f.properties as unknown as LoteProps;
              return <option key={p.id} value={p.id}>{p.nombre} — {p.localidad}</option>;
            })}
          </select>
        </div>
      )}
      {serie && serie.campanas.length > 1 && (
        <CampanaSelector
          campanas={serie.campanas}
          seleccionada={campana}
          onSelect={(c) => {
            setCompararCon(null);
            setCampana(c);
          }}
        />
      )}
      {tituloLote && (
        <div>
          <h2 className="text-lg font-semibold">{tituloLote}</h2>
          {loteProps && (
            <p className="text-sm text-neutral-600">
              {loteProps.localidad}, {loteProps.provincia} · {loteProps.superficie_ha} ha ·{" "}
              {loteProps.cultivo_tipico}
            </p>
          )}
          {loteProps?.notas_demo && <p className="text-xs text-neutral-500">{loteProps.notas_demo}</p>}
        </div>
      )}
      {serie && !compararCon && (
        <button
          className={`rounded border px-3 py-2 text-sm ${FOCUS}`}
          onClick={() => {
            const otra = serie.campanas.find((c) => c.campana === "2022/23" && c.campana !== campana)
              ?? serie.campanas.find((c) => c.campana !== campana);
            if (otra) setCompararCon(otra.campana);
          }}
        >
          Comparar campañas
        </button>
      )}
      {compararCon && (
        <div className="flex items-center gap-2">
          <select aria-label="Campaña a comparar" className={`rounded border p-2 ${FOCUS}`} value={compararCon}
            onChange={(e) => setCompararCon(e.target.value)}>
            {serie!.campanas.filter((c) => c.campana !== campana)
              .map((c) => <option key={c.campana}>{c.campana}</option>)}
          </select>
          <button className={`text-sm underline ${FOCUS}`} onClick={() => setCompararCon(null)}>
            Dejar de comparar
          </button>
        </div>
      )}
      {paraGrafico.length > 0 && (
        <>
          <SerieChart
            campanas={paraGrafico}
            historico={
              !compararCon && serie && serie.lote_id !== null && serie.campanas.length >= 3
                ? serie.campanas.filter((c) => c.campana !== campana)
                : []
            }
          />
          <p className="text-xs text-neutral-500">
            La línea muestra qué tan verde estuvo el lote visto desde el satélite. Más alto, más
            follaje vivo. Los días nublados se sacan.
          </p>
        </>
      )}
      {seleccionada[0] && (
        <div className="space-y-1">
          {seleccionada[0].relato ? (
            <p className="text-sm font-medium text-green-900">{seleccionada[0].relato}</p>
          ) : (
            seleccionada[0].fenologia.doble_cultivo && (
              <p className="text-sm text-green-800">
                Este lote tuvo doble cultivo: la curva marca dos picos en la misma campaña.
              </p>
            )
          )}
          {seleccionada[0].comparativa && (
            <p className="text-sm text-neutral-600">{seleccionada[0].comparativa}</p>
          )}
        </div>
      )}
    </main>
    <footer className="mx-auto w-full max-w-3xl px-4 py-3 text-xs text-neutral-500 space-y-1">
      <p>Contiene datos Copernicus Sentinel modificados (2017-2026).</p>
      <p>
        La anotación de doble cultivo es una heurística sobre la forma de la curva, no un
        clasificador.
      </p>
    </footer>
    </>
  );
}
