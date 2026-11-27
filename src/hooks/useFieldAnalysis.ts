"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { AnalyzeFieldError, postAnalyzeField } from "@/lib/api/analyzeField";
import { buildMockPreviewResponse } from "@/lib/geo/mockPreview";
import type {
  AnalysisStatus,
  AnalyzeFieldResponse,
  PolygonFeature,
} from "@/types/field";

interface UseFieldAnalysisResult {
  status: AnalysisStatus;
  data: AnalyzeFieldResponse | null;
  error: string | null;
  isMockData: boolean;
  analyze: (polygon: PolygonFeature) => Promise<void>;
  loadMockPreview: (polygon: PolygonFeature) => void;
  reset: () => void;
}

export function useFieldAnalysis(): UseFieldAnalysisResult {
  const [status, setStatus] = useState<AnalysisStatus>("idle");
  const [data, setData] = useState<AnalyzeFieldResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [isMockData, setIsMockData] = useState(false);
  const abortControllerRef = useRef<AbortController | null>(null);

  const cancelInFlight = useCallback(() => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
      abortControllerRef.current = null;
    }
  }, []);

  useEffect(() => {
    return () => cancelInFlight();
  }, [cancelInFlight]);

  const reset = useCallback(() => {
    cancelInFlight();
    setStatus("idle");
    setData(null);
    setError(null);
    setIsMockData(false);
  }, [cancelInFlight]);

  const loadMockPreview = useCallback(
    (polygon: PolygonFeature) => {
      cancelInFlight();
      setError(null);
      setData(buildMockPreviewResponse(polygon));
      setIsMockData(true);
      setStatus("success");
    },
    [cancelInFlight]
  );

  const analyze = useCallback(
    async (polygon: PolygonFeature) => {
      cancelInFlight();
      const controller = new AbortController();
      abortControllerRef.current = controller;

      setStatus("loading");
      setError(null);
      setIsMockData(false);

      try {
        const properties = (polygon.properties ?? {}) as Record<string, unknown>;
        const fieldCode =
          typeof properties.field_code === "string"
            ? properties.field_code
            : "MP_CUSTOM";
        const result = await postAnalyzeField(
          {
            geometry: polygon.geometry,
            field_code: fieldCode,
            name: typeof properties.name === "string" ? properties.name : "Madhya Pradesh Field",
            crop_type: typeof properties.crop_type === "string" ? properties.crop_type : "Soybean",
          },
          controller.signal
        );

        if (controller.signal.aborted) return;
        setData(result);
        setIsMockData(false);
        setStatus("success");
      } catch (err) {
        if (controller.signal.aborted) return;

        if (err instanceof AnalyzeFieldError) {
          setError(err.message);
        } else if (err instanceof Error) {
          setError(err.message);
        } else {
          setError("Unexpected error while analyzing field.");
        }
        setStatus("error");
      }
    },
    [cancelInFlight]
  );

  return { status, data, error, isMockData, analyze, loadMockPreview, reset };
}
