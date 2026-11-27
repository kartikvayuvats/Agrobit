"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  Code2,
  MapPin,
  Satellite,
  Sparkles,
  Wifi,
  WifiOff,
  X,
} from "lucide-react";
import AgrobitMap, { LayerVisibility } from "@/components/AgrobitMap";
import DashboardPanel, { PanelTab } from "@/components/DashboardPanel";
import {
  analyzeField,
  checkHealth,
  generateTramlines,
} from "@/lib/api";
import { FIELD_PRESETS, REGION_BOOKMARKS } from "@/lib/presets";
import {
  FieldAnalysisResponse,
  GeoJSONFeatureCollection,
  GeoJSONPolygon,
  HealthResponse,
} from "@/types/agrobit";

export default function AgrobitPage() {
  const initialPreset = FIELD_PRESETS[0];

  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthError, setHealthError] = useState<string | null>(null);

  const [fieldCode, setFieldCode] = useState(initialPreset.field_code);
  const [fieldName, setFieldName] = useState(initialPreset.name);
  const [cropType, setCropType] = useState(initialPreset.crop_type);
  const [fieldLocation, setFieldLocation] = useState(initialPreset.location);
  const [geometry, setGeometry] = useState<GeoJSONPolygon>(initialPreset.geometry);
  const [maxCloudCover, setMaxCloudCover] = useState(20);

  const [analysis, setAnalysis] = useState<FieldAnalysisResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [tramlines, setTramlines] = useState<GeoJSONFeatureCollection | null>(null);
  const [tramlineHeading, setTramlineHeading] = useState<number | null>(null);
  const [tramlinesLoading, setTramlinesLoading] = useState(false);

  const [activeTab, setActiveTab] = useState<PanelTab>("overview");
  const [selectedZoneId, setSelectedZoneId] = useState<number | null>(null);
  const [selectedPinNumber, setSelectedPinNumber] = useState<number | null>(null);

  const [layers, setLayers] = useState<LayerVisibility>({
    boundary: true,
    ndvi: true,
    ndwi: false,
    zones: true,
    tramlines: true,
    pins: true,
  });
  const [overlayOpacity, setOverlayOpacity] = useState(0.75);

  const [flyToTarget, setFlyToTarget] = useState<{
    center: [number, number];
    zoom: number;
    nonce: number;
  } | null>(null);
  const [fitPolygonNonce, setFitPolygonNonce] = useState(0);
  const [isDrawing, setIsDrawing] = useState(false);

  const [geoModalOpen, setGeoModalOpen] = useState(false);
  const [geoInputText, setGeoInputText] = useState("");
  const [geoInputError, setGeoInputError] = useState<string | null>(null);

  // Check FastAPI backend health on load
  useEffect(() => {
    checkHealth()
      .then((res) => {
        setHealth(res);
        setHealthError(null);
      })
      .catch((err) => {
        setHealthError(err instanceof Error ? err.message : "Backend unreachable");
      });
  }, []);

  const handleToggleLayer = useCallback((key: keyof LayerVisibility) => {
    setLayers((prev) => {
      const next = { ...prev, [key]: !prev[key] };
      // Keep NDVI & NDWI mutually exclusive when enabling one for visual clarity
      if (key === "ndvi" && next.ndvi) next.ndwi = false;
      if (key === "ndwi" && next.ndwi) next.ndvi = false;
      return next;
    });
  }, []);

  const handleAnalyze = async (targetGeom?: GeoJSONPolygon, customMeta?: { code: string; name: string; crop: string; location: string }) => {
    const geom = targetGeom || geometry;
    const code = customMeta?.code || fieldCode;
    const name = customMeta?.name || fieldName;
    const crop = customMeta?.crop || cropType;

    setLoading(true);
    setError(null);
    setFitPolygonNonce((n) => n + 1);

    try {
      const res = await analyzeField({
        field_code: code,
        name,
        crop_type: crop,
        geometry: geom,
        max_cloud_cover: maxCloudCover,
        force_cache: false,
        tramline_spacing_meters: 12.0,
        tramline_heading_deg: tramlineHeading,
      });
      setAnalysis(res);
      setTramlines(res.ab_tramlines_geojson);
      setSelectedZoneId(res.management_zones[0]?.zone_id ?? null);
      setSelectedPinNumber(res.scouting_pins[0]?.pin_number ?? null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to analyze Sentinel-2 scene.");
    } finally {
      setLoading(false);
    }
  };

  const handleRegenerateTramlines = async () => {
    setTramlinesLoading(true);
    setError(null);
    try {
      const gj = await generateTramlines({
        geometry,
        spacing_meters: 12.0,
        heading_deg: tramlineHeading,
      });
      setTramlines(gj);
      setLayers((prev) => ({ ...prev, tramlines: true }));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to generate AB tramlines.");
    } finally {
      setTramlinesLoading(false);
    }
  };

  const handleBookmarkChange = (bookmarkId: string) => {
    const found = REGION_BOOKMARKS.find((b) => b.id === bookmarkId);
    if (!found) return;
    setFlyToTarget({
      center: found.center,
      zoom: found.zoom,
      nonce: Date.now(),
    });
  };

  const handleSelectPin = useCallback(
    (pinNumber: number) => {
      setSelectedPinNumber(pinNumber);
      setActiveTab("scouting");
      const pin = analysis?.scouting_pins.find((p) => p.pin_number === pinNumber);
      if (pin) {
        setFlyToTarget({
          center: pin.coordinates,
          zoom: 15.8,
          nonce: Date.now(),
        });
      }
    },
    [analysis?.scouting_pins]
  );

  const handleSelectZone = useCallback((zoneId: number) => {
    setSelectedZoneId(zoneId);
  }, []);

  const handleApplyGeoJSON = () => {
    setGeoInputError(null);
    try {
      const parsed = JSON.parse(geoInputText);
      const rawGeom =
        parsed?.type === "Feature"
          ? parsed.geometry
          : parsed?.geometry?.type === "Polygon"
            ? parsed.geometry
            : parsed;

      if (rawGeom?.type !== "Polygon" || !Array.isArray(rawGeom?.coordinates)) {
        throw new Error("Paste a GeoJSON Polygon, Feature, or Request JSON containing a Polygon.");
      }

      if (parsed?.field_code) setFieldCode(String(parsed.field_code));
      if (parsed?.name) setFieldName(String(parsed.name));
      if (parsed?.crop_type) setCropType(String(parsed.crop_type));
      setFieldLocation("Custom GeoJSON Boundary");

      setGeometry(rawGeom as GeoJSONPolygon);
      setAnalysis(null);
      setTramlines(null);
      setGeoModalOpen(false);
      setFitPolygonNonce((n) => n + 1);
    } catch (err) {
      setGeoInputError(err instanceof Error ? err.message : "Invalid JSON.");
    }
  };

  const handleDrawnPolygon = (drawn: GeoJSONPolygon) => {
    setFieldCode("CUSTOM_FIELD_01");
    setFieldName("Custom Drawn Agricultural Field");
    setFieldLocation("User Drawn Boundary");
    setGeometry(drawn);
    setAnalysis(null);
    setTramlines(null);
    setFitPolygonNonce((n) => n + 1);
  };

  return (
    <div className="flex h-screen w-screen flex-col overflow-hidden bg-[#090d0b] text-slate-100">
      {/* Top Navigation & Controls */}
      <header className="flex flex-wrap items-center justify-between gap-3 border-b border-emerald-950 bg-[#0b110e] px-4 py-2.5">
        <div className="flex items-center gap-3">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-emerald-600/20 text-emerald-400 ring-1 ring-emerald-500/40">
            <Satellite className="h-5 w-5" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h1 className="text-base font-bold tracking-tight text-white">Agrobit</h1>
              <span className="rounded-md bg-emerald-500/15 px-1.5 py-0.5 text-[10px] font-semibold text-emerald-300">
                Sentinel-2 L2A
              </span>
            </div>
            <p className="text-[11px] text-slate-400">
              Precision Agriculture &amp; GIS Intelligence
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {/* Agricultural Region Navigation */}
          <div className="flex items-center gap-1.5 rounded-xl border border-emerald-950 bg-slate-950 px-2.5 py-1.5 text-xs">
            <MapPin className="h-3.5 w-3.5 text-emerald-400" />
            <select
              aria-label="Navigate Region"
              defaultValue=""
              onChange={(e) => handleBookmarkChange(e.target.value)}
              className="bg-transparent text-xs text-slate-200 outline-none"
            >
              <option value="" disabled className="bg-slate-900">
                Fly to Region...
              </option>
              {REGION_BOOKMARKS.map((b) => (
                <option key={b.id} value={b.id} className="bg-slate-900">
                  {b.label}
                </option>
              ))}
            </select>
          </div>

          {/* Preset Field Selection */}
          <select
            aria-label="Select Field"
            value={fieldCode}
            onChange={(e) => {
              const preset = FIELD_PRESETS.find((p) => p.field_code === e.target.value);
              if (!preset) return;
              setFieldCode(preset.field_code);
              setFieldName(preset.name);
              setCropType(preset.crop_type);
              setFieldLocation(preset.location);
              setGeometry(preset.geometry);
              setAnalysis(null);
              setTramlines(null);
              setFitPolygonNonce((n) => n + 1);
            }}
            className="rounded-xl border border-emerald-950 bg-slate-950 px-2.5 py-1.5 text-xs text-slate-200 outline-none"
          >
            {FIELD_PRESETS.map((p) => (
              <option key={p.id} value={p.field_code} className="bg-slate-900">
                {p.name} ({p.field_code})
              </option>
            ))}
            {!FIELD_PRESETS.some((p) => p.field_code === fieldCode) && (
              <option value={fieldCode} className="bg-slate-900">
                {fieldName} ({fieldCode})
              </option>
            )}
          </select>

          <button
            type="button"
            onClick={() => {
              setGeoInputText(
                JSON.stringify(
                  {
                    field_code: fieldCode,
                    name: fieldName,
                    crop_type: cropType,
                    geometry,
                  },
                  null,
                  2
                )
              );
              setGeoInputError(null);
              setGeoModalOpen(true);
            }}
            className="flex items-center gap-1.5 rounded-xl border border-emerald-950 bg-slate-950 px-3 py-1.5 text-xs font-medium text-slate-200 hover:border-emerald-500/50"
          >
            <Code2 className="h-3.5 w-3.5 text-emerald-400" />
            Paste GeoJSON
          </button>

          <label className="flex items-center gap-1.5 rounded-xl border border-emerald-950 bg-slate-950 px-2.5 py-1.5 text-xs text-slate-300">
            <span>Max Cloud %</span>
            <input
              type="number"
              min={1}
              max={100}
              value={maxCloudCover}
              onChange={(e) => setMaxCloudCover(Number(e.target.value) || 10)}
              className="w-12 bg-transparent text-right font-semibold text-white outline-none"
            />
          </label>

          <button
            type="button"
            disabled={loading}
            onClick={() => handleAnalyze()}
            className="flex items-center gap-1.5 rounded-xl bg-emerald-600 px-3.5 py-1.5 text-xs font-semibold text-white shadow-lg shadow-emerald-950/50 transition hover:bg-emerald-500 disabled:opacity-60"
          >
            <Sparkles className="h-3.5 w-3.5" />
            {loading ? "Analyzing..." : "Analyze Live Sentinel-2"}
          </button>

          {/* Backend Connection Pill */}
          <div
            title={
              health
                ? `${health.service} (${health.stac_endpoint})`
                : healthError || "Checking backend..."
            }
            className={`flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-medium ${
              health
                ? "border-emerald-500/40 bg-emerald-500/10 text-emerald-300"
                : "border-red-500/40 bg-red-500/10 text-red-300"
            }`}
          >
            {health ? <Wifi className="h-3 w-3" /> : <WifiOff className="h-3 w-3" />}
            {health ? "API Online" : "API Offline"}
          </div>
        </div>
      </header>

      {/* Main Workspace: Interactive Map + Tabbed Analytics Panel */}
      <main className="grid min-h-0 flex-1 grid-cols-1 lg:grid-cols-12">
        <section className="relative min-h-[380px] lg:col-span-7 xl:col-span-8">
          <AgrobitMap
            activeGeometry={geometry}
            fieldLabel={{ field_code: fieldCode, name: fieldName, crop_type: cropType }}
            analysis={analysis}
            tramlines={tramlines}
            layers={layers}
            onToggleLayer={handleToggleLayer}
            overlayOpacity={overlayOpacity}
            onChangeOpacity={setOverlayOpacity}
            selectedZoneId={selectedZoneId}
            onSelectZone={handleSelectZone}
            selectedPinNumber={selectedPinNumber}
            onSelectPin={handleSelectPin}
            flyToTarget={flyToTarget}
            fitPolygonNonce={fitPolygonNonce}
            isDrawing={isDrawing}
            onToggleDrawing={setIsDrawing}
            onCompleteDrawnPolygon={handleDrawnPolygon}
          />
        </section>

        <section className="min-h-0 lg:col-span-5 xl:col-span-4">
          <DashboardPanel
            activeTab={activeTab}
            onChangeTab={setActiveTab}
            fieldMeta={{
              field_code: fieldCode,
              name: fieldName,
              crop_type: cropType,
              location: fieldLocation,
            }}
            geometry={geometry}
            analysis={analysis}
            loading={loading}
            error={error}
            selectedZoneId={selectedZoneId}
            onSelectZone={handleSelectZone}
            tramlines={tramlines}
            tramlineHeading={tramlineHeading}
            onChangeTramlineHeading={setTramlineHeading}
            onRegenerateTramlines={handleRegenerateTramlines}
            tramlinesLoading={tramlinesLoading}
            selectedPinNumber={selectedPinNumber}
            onSelectPin={handleSelectPin}
          />
        </section>
      </main>

      {/* Paste GeoJSON / Request Modal */}
      {geoModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm">
          <div className="w-full max-w-lg rounded-2xl border border-emerald-900/60 bg-[#0d1410] p-5 shadow-2xl">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-bold text-white">
                Load Custom Field Boundary (GeoJSON)
              </h2>
              <button
                type="button"
                onClick={() => setGeoModalOpen(false)}
                className="rounded-lg p-1 text-slate-400 hover:bg-slate-800 hover:text-white"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <p className="mt-1 text-xs text-slate-400">
              Paste your field GeoJSON Polygon, Feature, or full API request JSON (for example, your Kothri Kalan polygon).
            </p>

            <textarea
              rows={10}
              value={geoInputText}
              onChange={(e) => setGeoInputText(e.target.value)}
              className="mt-3 w-full rounded-xl border border-slate-800 bg-slate-950 p-3 font-mono text-xs text-emerald-200 outline-none focus:border-emerald-500"
            />

            {geoInputError && (
              <p className="mt-2 text-xs text-red-300">{geoInputError}</p>
            )}

            <div className="mt-4 flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setGeoModalOpen(false)}
                className="rounded-lg bg-slate-800 px-3 py-1.5 text-xs text-slate-300 hover:bg-slate-700"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={handleApplyGeoJSON}
                className="rounded-lg bg-emerald-600 px-4 py-1.5 text-xs font-semibold text-white hover:bg-emerald-500"
              >
                Apply Boundary
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

