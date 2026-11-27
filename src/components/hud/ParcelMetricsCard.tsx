"use client";

import {
  Compass,
  Loader2,
  Maximize2,
  Pentagon,
  Ruler,
  Sparkles,
  Trash2,
} from "lucide-react";
import type { DrawMode } from "@/components/map/FieldMap";
import {
  formatCoordinate,
  formatHectares,
  formatMeters,
} from "@/lib/geo/metrics";
import type { AnalysisStatus, ParcelMetrics } from "@/types/field";

interface ParcelMetricsCardProps {
  metrics: ParcelMetrics | null;
  drawMode: DrawMode;
  analysisStatus: AnalysisStatus;
  onStartDraw: () => void;
  onClear: () => void;
  onAnalyze: () => void;
}

export function ParcelMetricsCard({
  metrics,
  drawMode,
  analysisStatus,
  onStartDraw,
  onClear,
  onAnalyze,
}: ParcelMetricsCardProps) {
  const isDrawing = drawMode === "draw_polygon";
  const isAnalyzing = analysisStatus === "loading";

  return (
    <section
      aria-label="Parcel geometry and controls"
      className="pointer-events-auto w-full max-w-[340px] rounded-2xl border border-white/10 bg-[#111614]/80 p-4 text-zinc-100 shadow-2xl backdrop-blur-xl transition-all duration-200"
    >
      <div className="mb-3 flex items-center justify-between border-b border-white/10 pb-2.5">
        <div className="flex items-center gap-2">
          <span className="flex h-2 w-2 rounded-full bg-emerald-400 shadow-[0_0_8px_rgba(52,211,153,0.8)]" />
          <span className="text-[11px] font-semibold tracking-[0.14em] text-zinc-300 uppercase">
            Agrobit GIS
          </span>
        </div>
        <span className="rounded-full border border-emerald-500/25 bg-emerald-500/10 px-2 py-0.5 font-mono text-[10px] text-emerald-300">
          Salinas Valley, CA
        </span>
      </div>

      {metrics ? (
        <div className="grid grid-cols-2 gap-2.5">
          <div className="rounded-xl border border-emerald-500/20 bg-emerald-950/25 p-3">
            <div className="mb-1 flex items-center gap-1.5 text-[11px] text-emerald-300/80">
              <Maximize2 className="h-3.5 w-3.5 text-emerald-400" />
              <span>Parcel Area</span>
            </div>
            <p className="font-mono text-lg font-semibold tracking-tight text-white">
              {formatHectares(metrics.areaHectares)}
            </p>
          </div>

          <div className="rounded-xl border border-sky-500/20 bg-sky-950/25 p-3">
            <div className="mb-1 flex items-center gap-1.5 text-[11px] text-sky-300/80">
              <Ruler className="h-3.5 w-3.5 text-sky-400" />
              <span>Perimeter</span>
            </div>
            <p className="font-mono text-lg font-semibold tracking-tight text-white">
              {formatMeters(metrics.perimeterMeters)}
            </p>
          </div>

          <div className="col-span-2 flex items-center justify-between rounded-xl border border-white/8 bg-black/20 px-3 py-2 text-[11px] text-zinc-400">
            <span className="flex items-center gap-1.5">
              <Compass className="h-3.5 w-3.5 text-emerald-400/80" />
              <span className="font-mono text-zinc-300">
                {formatCoordinate(metrics.centroid[1], "lat")},{" "}
                {formatCoordinate(metrics.centroid[0], "lng")}
              </span>
            </span>
            <span className="font-mono text-zinc-400">
              {metrics.vertexCount} pts
            </span>
          </div>
        </div>
      ) : (
        <div className="rounded-xl border border-dashed border-white/15 bg-black/25 p-3.5 text-xs leading-relaxed text-zinc-400">
          {isDrawing ? (
            <span className="text-emerald-300">
              Click on the satellite map to place boundary vertices. Double-click
              the final point to close the parcel.
            </span>
          ) : (
            <span>
              Draw an agricultural field boundary to compute area, perimeter,
              and run agronomic analysis.
            </span>
          )}
        </div>
      )}

      <div className="mt-3.5 flex items-center gap-2">
        <button
          type="button"
          onClick={onStartDraw}
          className={`flex flex-1 cursor-pointer items-center justify-center gap-1.5 rounded-xl px-3 py-2 text-xs font-medium transition-all ${
            isDrawing
              ? "border border-emerald-400/50 bg-emerald-500/20 text-emerald-200"
              : "border border-white/12 bg-white/8 text-zinc-100 hover:border-emerald-400/40 hover:bg-white/12"
          }`}
        >
          <Pentagon className="h-3.5 w-3.5" />
          <span>{metrics ? "Redraw" : isDrawing ? "Drawing..." : "Draw Field"}</span>
        </button>

        {metrics && (
          <>
            <button
              type="button"
              onClick={onAnalyze}
              disabled={isAnalyzing}
              className="flex flex-1 cursor-pointer items-center justify-center gap-1.5 rounded-xl border border-emerald-400/35 bg-emerald-500/20 px-3 py-2 text-xs font-medium text-emerald-200 transition-all hover:bg-emerald-500/30 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {isAnalyzing ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <Sparkles className="h-3.5 w-3.5" />
              )}
              <span>{isAnalyzing ? "Analyzing" : "Analyze"}</span>
            </button>

            <button
              type="button"
              onClick={onClear}
              aria-label="Clear field boundary"
              title="Clear field boundary"
              className="flex cursor-pointer items-center justify-center rounded-xl border border-white/10 bg-white/5 p-2 text-zinc-400 transition-colors hover:border-red-400/30 hover:bg-red-500/10 hover:text-red-300"
            >
              <Trash2 className="h-3.5 w-3.5" />
            </button>
          </>
        )}
      </div>
    </section>
  );
}
