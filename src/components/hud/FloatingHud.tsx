"use client";

import type { DrawMode } from "@/components/map/FieldMap";
import { DiagnosisCard } from "@/components/hud/DiagnosisCard";
import { LayerDock } from "@/components/hud/LayerDock";
import { LocationSearch } from "@/components/hud/LocationSearch";
import { ParcelMetricsCard } from "@/components/hud/ParcelMetricsCard";
import type { GeocodedPlace } from "@/lib/geo/geocode";
import type {
  AnalysisStatus,
  AnalyzeFieldResponse,
  LayerVisibility,
  ParcelMetrics,
} from "@/types/field";

interface FloatingHudProps {
  metrics: ParcelMetrics | null;
  drawMode: DrawMode;
  analysisStatus: AnalysisStatus;
  analysisData: AnalyzeFieldResponse | null;
  analysisError: string | null;
  isMockData: boolean;
  layerVisibility: LayerVisibility;
  onStartDraw: () => void;
  onClear: () => void;
  onAnalyze: () => void;
  onLoadMockPreview: () => void;
  onLayerChange: (next: LayerVisibility) => void;
  onSelectPlace: (place: GeocodedPlace) => void;
}

export function FloatingHud({
  metrics,
  drawMode,
  analysisStatus,
  analysisData,
  analysisError,
  isMockData,
  layerVisibility,
  onStartDraw,
  onClear,
  onAnalyze,
  onLoadMockPreview,
  onLayerChange,
  onSelectPlace,
}: FloatingHudProps) {
  return (
    <div className="pointer-events-none fixed inset-0 z-20 flex flex-col justify-between p-4 sm:p-5">
      <div className="flex flex-col items-start justify-between gap-3 lg:flex-row">
        <ParcelMetricsCard
          metrics={metrics}
          drawMode={drawMode}
          analysisStatus={analysisStatus}
          onStartDraw={onStartDraw}
          onClear={onClear}
          onAnalyze={onAnalyze}
        />

        <div className="flex w-full justify-start lg:w-auto lg:justify-center">
          <LocationSearch onSelectPlace={onSelectPlace} />
        </div>

        <DiagnosisCard
          hasPolygon={Boolean(metrics)}
          status={analysisStatus}
          diagnosis={analysisData?.diagnosis ?? null}
          error={analysisError}
          isMockData={isMockData}
          onRetry={onAnalyze}
          onLoadMockPreview={onLoadMockPreview}
        />
      </div>

      <div className="flex justify-center pb-1">
        <LayerDock
          visibility={layerVisibility}
          hasNdviData={Boolean(analysisData?.ndvi)}
          hasTramlinesData={Boolean(
            analysisData?.tramlines && analysisData.tramlines.features.length > 0
          )}
          onChange={onLayerChange}
        />
      </div>
    </div>
  );
}
