"use client";

import {
  AlertCircle,
  Bot,
  CheckCircle2,
  Loader2,
  RefreshCw,
} from "lucide-react";
import type { AgronomistDiagnosis, AnalysisStatus } from "@/types/field";

interface DiagnosisCardProps {
  hasPolygon: boolean;
  status: AnalysisStatus;
  diagnosis: AgronomistDiagnosis | string | null;
  error: string | null;
  isMockData: boolean;
  onRetry: () => void;
  onLoadMockPreview: () => void;
}

export function DiagnosisCard({
  hasPolygon,
  status,
  diagnosis,
  error,
  isMockData,
  onRetry,
  onLoadMockPreview,
}: DiagnosisCardProps) {
  return (
    <section
      aria-label="AI Agronomist Diagnosis"
      className="pointer-events-auto w-full max-w-[360px] rounded-2xl border border-white/10 bg-[#111614]/80 p-4 text-zinc-100 shadow-2xl backdrop-blur-xl transition-all duration-200"
    >
      <div className="mb-3 flex items-center justify-between border-b border-white/10 pb-2.5">
        <div className="flex items-center gap-2">
          <Bot className="h-4 w-4 text-emerald-400" />
          <h2 className="text-xs font-semibold tracking-wider text-zinc-200 uppercase">
            AI Agronomist
          </h2>
        </div>
        <StatusPill
          status={status}
          hasPolygon={hasPolygon}
          isMockData={isMockData}
        />
      </div>

      {status === "idle" && (
        <div className="space-y-3">
          <p className="text-xs leading-relaxed text-zinc-400">
            {hasPolygon
              ? "Field boundary captured. Click Analyze to query POST /api/analyze-field, or preview sample overlays locally."
              : "No active parcel selected. Draw a field boundary on the map to begin."}
          </p>
          {hasPolygon && (
            <button
              type="button"
              onClick={onLoadMockPreview}
              className="w-full cursor-pointer rounded-xl border border-amber-400/25 bg-amber-500/10 px-3 py-1.5 text-[11px] font-medium text-amber-200 transition-colors hover:bg-amber-500/20"
            >
              Preview Sample NDVI &amp; Tramlines (Mock)
            </button>
          )}
        </div>
      )}

      {status === "loading" && (
        <div className="space-y-2.5 py-1">
          <div className="flex items-center gap-2 text-xs text-emerald-300">
            <Loader2 className="h-3.5 w-3.5 animate-spin" />
            <span>Evaluating vegetation index &amp; equipment paths...</span>
          </div>
          <div className="h-2.5 w-full animate-pulse rounded bg-white/10" />
          <div className="h-2.5 w-4/5 animate-pulse rounded bg-white/10" />
          <div className="h-2.5 w-3/5 animate-pulse rounded bg-white/10" />
        </div>
      )}

      {status === "error" && (
        <div className="space-y-3">
          <div className="flex items-start gap-2 rounded-xl border border-red-500/25 bg-red-500/10 p-3 text-xs text-red-200">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-400" />
            <div className="space-y-1">
              <p className="font-medium text-red-100">Analysis unavailable</p>
              <p className="leading-relaxed text-red-200/80">
                {error || "Failed to reach /api/analyze-field."}
              </p>
            </div>
          </div>
          {hasPolygon && (
            <div className="flex gap-2">
              <button
                type="button"
                onClick={onRetry}
                className="flex flex-1 cursor-pointer items-center justify-center gap-1.5 rounded-xl border border-white/12 bg-white/8 px-3 py-2 text-xs font-medium text-zinc-200 transition-colors hover:bg-white/12"
              >
                <RefreshCw className="h-3.5 w-3.5" />
                <span>Retry</span>
              </button>
              <button
                type="button"
                onClick={onLoadMockPreview}
                className="flex-1 cursor-pointer rounded-xl border border-amber-400/25 bg-amber-500/10 px-3 py-2 text-xs font-medium text-amber-200 transition-colors hover:bg-amber-500/20"
              >
                Sample Preview
              </button>
            </div>
          )}
        </div>
      )}

      {status === "success" && (
        <DiagnosisBody diagnosis={diagnosis} />
      )}
    </section>
  );
}

function StatusPill({
  status,
  hasPolygon,
  isMockData,
}: {
  status: AnalysisStatus;
  hasPolygon: boolean;
  isMockData: boolean;
}) {
  if (status === "loading") {
    return (
      <span className="rounded-full border border-emerald-400/30 bg-emerald-500/15 px-2 py-0.5 text-[10px] font-medium text-emerald-300">
        Processing
      </span>
    );
  }
  if (status === "success") {
    if (isMockData) {
      return (
        <span className="rounded-full border border-amber-400/35 bg-amber-500/15 px-2 py-0.5 text-[10px] font-medium text-amber-200">
          Sample Preview (Mock)
        </span>
      );
    }
    return (
      <span className="flex items-center gap-1 rounded-full border border-emerald-400/30 bg-emerald-500/15 px-2 py-0.5 text-[10px] font-medium text-emerald-300">
        <CheckCircle2 className="h-3 w-3" />
        Live Analysis
      </span>
    );
  }
  if (status === "error") {
    return (
      <span className="rounded-full border border-red-400/30 bg-red-500/15 px-2 py-0.5 text-[10px] font-medium text-red-300">
        Error
      </span>
    );
  }
  return (
    <span className="rounded-full border border-white/10 bg-white/5 px-2 py-0.5 text-[10px] font-medium text-zinc-400">
      {hasPolygon ? "Ready to Analyze" : "Standby"}
    </span>
  );
}

function DiagnosisBody({
  diagnosis,
}: {
  diagnosis: AgronomistDiagnosis | string | null;
}) {
  if (!diagnosis) {
    return (
      <p className="text-xs leading-relaxed text-zinc-400">
        Analysis completed, but no diagnosis payload was returned by the backend.
      </p>
    );
  }

  if (typeof diagnosis === "string") {
    return (
      <p className="text-xs leading-relaxed whitespace-pre-line text-zinc-200">
        {diagnosis}
      </p>
    );
  }

  return (
    <div className="space-y-2.5 text-xs">
      {(diagnosis.ndviMean !== undefined || diagnosis.stressLevel) && (
        <div className="flex flex-wrap gap-2">
          {typeof diagnosis.ndviMean === "number" && (
            <span className="rounded-lg border border-emerald-500/25 bg-emerald-500/10 px-2.5 py-1 font-mono text-[11px] text-emerald-300">
              Mean NDVI: {diagnosis.ndviMean.toFixed(2)}
            </span>
          )}
          {diagnosis.stressLevel && (
            <span className="rounded-lg border border-white/10 bg-white/5 px-2.5 py-1 text-[11px] text-zinc-300">
              Status: {diagnosis.stressLevel}
            </span>
          )}
        </div>
      )}

      <p className="leading-relaxed text-zinc-200">{diagnosis.summary}</p>

      {diagnosis.recommendations && diagnosis.recommendations.length > 0 && (
        <ul className="space-y-1 border-t border-white/10 pt-2 text-zinc-300">
          {diagnosis.recommendations.map((rec, idx) => (
            <li key={idx} className="flex items-start gap-2">
              <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-emerald-400" />
              <span className="leading-relaxed">{rec}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
