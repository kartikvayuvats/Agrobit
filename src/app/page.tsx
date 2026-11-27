"use client";

import { useCallback, useMemo, useRef, useState } from "react";
import { FloatingHud } from "@/components/hud/FloatingHud";
import {
  FieldMap,
  type DrawMode,
  type FieldMapHandle,
} from "@/components/map/FieldMap";
import { useFieldAnalysis } from "@/hooks/useFieldAnalysis";
import { DEFAULT_LAYER_VISIBILITY } from "@/lib/geo/constants";
import type { GeocodedPlace } from "@/lib/geo/geocode";
import { computeParcelMetrics } from "@/lib/geo/metrics";
import type { LayerVisibility, PolygonFeature } from "@/types/field";

export default function HomePage() {
  const mapRef = useRef<FieldMapHandle | null>(null);
  const [polygon, setPolygon] = useState<PolygonFeature | null>(null);
  const [drawMode, setDrawMode] = useState<DrawMode>("simple_select");
  const [layerVisibility, setLayerVisibility] = useState<LayerVisibility>(
    DEFAULT_LAYER_VISIBILITY
  );

  const { status, data, error, isMockData, analyze, loadMockPreview, reset } =
    useFieldAnalysis();

  const metrics = useMemo(() => computeParcelMetrics(polygon), [polygon]);

  const handlePolygonChange = useCallback(
    (nextPolygon: PolygonFeature | null) => {
      setPolygon(nextPolygon);
      if (!nextPolygon) {
        reset();
      }
    },
    [reset]
  );

  const handleStartDraw = useCallback(() => {
    mapRef.current?.startDrawing();
  }, []);

  const handleClear = useCallback(() => {
    mapRef.current?.clearDrawing();
    reset();
  }, [reset]);

  const handleAnalyze = useCallback(() => {
    if (!polygon || !metrics) return;
    void analyze(polygon, metrics);
  }, [analyze, metrics, polygon]);

  const handleLoadMockPreview = useCallback(() => {
    if (!polygon) return;
    loadMockPreview(polygon);
  }, [loadMockPreview, polygon]);

  const handleSelectPlace = useCallback((place: GeocodedPlace) => {
    mapRef.current?.flyToLocation(place.center, place.bbox);
  }, []);

  return (
    <main className="relative h-dvh w-screen overflow-hidden bg-[#0b0f0d]">
      <FieldMap
        ref={mapRef}
        onPolygonChange={handlePolygonChange}
        onDrawModeChange={setDrawMode}
        layerVisibility={layerVisibility}
        ndviSource={data?.ndvi ?? null}
        tramlinesGeoJson={data?.tramlines ?? null}
      />

      <FloatingHud
        metrics={metrics}
        drawMode={drawMode}
        analysisStatus={status}
        analysisData={data}
        analysisError={error}
        isMockData={isMockData}
        layerVisibility={layerVisibility}
        onStartDraw={handleStartDraw}
        onClear={handleClear}
        onAnalyze={handleAnalyze}
        onLoadMockPreview={handleLoadMockPreview}
        onLayerChange={setLayerVisibility}
        onSelectPlace={handleSelectPlace}
      />
    </main>
  );
}
