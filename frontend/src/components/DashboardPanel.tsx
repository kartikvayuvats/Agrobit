"use client";

import React, { useState } from "react";
import {
  Activity,
  AlertTriangle,
  Compass,
  Download,
  FileSpreadsheet,
  FileJson,
  FolderArchive,
  Layers,
  MapPin,
  RefreshCw,
  Satellite,
  ShieldAlert,
  Tractor,
} from "lucide-react";
import {
  FieldAnalysisResponse,
  GeoJSONFeatureCollection,
  GeoJSONPolygon,
  TramlinesMetadata,
} from "@/types/agrobit";
import { ZONE_COLORS } from "@/lib/presets";
import { downloadPrescriptionFile } from "@/lib/api";

export type PanelTab = "overview" | "zones" | "tractor" | "scouting" | "export";

interface DashboardPanelProps {
  activeTab: PanelTab;
  onChangeTab: (tab: PanelTab) => void;
  fieldMeta: { field_code: string; name: string; crop_type: string; location?: string };
  geometry: GeoJSONPolygon;
  analysis: FieldAnalysisResponse | null;
  loading: boolean;
  error: string | null;
  selectedZoneId: number | null;
  onSelectZone: (zoneId: number) => void;
  tramlines: GeoJSONFeatureCollection | null;
  tramlineHeading: number | null;
  onChangeTramlineHeading: (heading: number | null) => void;
  onRegenerateTramlines: () => Promise<void>;
  tramlinesLoading: boolean;
  selectedPinNumber: number | null;
  onSelectPin: (pinNumber: number) => void;
}

export default function DashboardPanel({
  activeTab,
  onChangeTab,
  fieldMeta,
  geometry,
  analysis,
  loading,
  error,
  selectedZoneId,
  onSelectZone,
  tramlines,
  tramlineHeading,
  onChangeTramlineHeading,
  onRegenerateTramlines,
  tramlinesLoading,
  selectedPinNumber,
  onSelectPin,
}: DashboardPanelProps) {
  const [downloading, setDownloading] = useState<string | null>(null);
  const [downloadMsg, setDownloadMsg] = useState<string | null>(null);
  const [downloadErr, setDownloadErr] = useState<string | null>(null);

  const tramMeta = (tramlines?.metadata || analysis?.tramlines_metadata) as
    | TramlinesMetadata
    | null
    | undefined;

  const handleDownload = async (format: "geojson" | "csv" | "shapefile") => {
    if (!analysis) return;
    setDownloading(format);
    setDownloadMsg(null);
    setDownloadErr(null);
    try {
      const filename = await downloadPrescriptionFile(format, analysis, {
        name: fieldMeta.name,
        crop_type: fieldMeta.crop_type,
        geometry,
      });
      setDownloadMsg(`Downloaded ${filename}`);
    } catch (err) {
      setDownloadErr(err instanceof Error ? err.message : "Download failed.");
    } finally {
      setDownloading(null);
    }
  };

  const tabs: { id: PanelTab; label: string; icon: React.ReactNode }[] = [
    { id: "overview", label: "Overview", icon: <Activity className="h-3.5 w-3.5" /> },
    { id: "zones", label: "Zones", icon: <Layers className="h-3.5 w-3.5" /> },
    { id: "tractor", label: "Tractor", icon: <Tractor className="h-3.5 w-3.5" /> },
    { id: "scouting", label: "Scouting", icon: <MapPin className="h-3.5 w-3.5" /> },
    { id: "export", label: "Export", icon: <Download className="h-3.5 w-3.5" /> },
  ];

  const selectedZone =
    analysis?.management_zones.find((z) => z.zone_id === selectedZoneId) ||
    analysis?.management_zones[0] ||
    null;

  return (
    <aside className="flex h-full flex-col border-l border-emerald-950 bg-[#0c120f] text-slate-100">
      {/* Tab Bar */}
      <div className="grid grid-cols-5 border-b border-emerald-950 bg-slate-950/70 p-1">
        {tabs.map((tab) => (
          <button
            key={tab.id}
            type="button"
            onClick={() => onChangeTab(tab.id)}
            className={`flex flex-col items-center justify-center gap-1 rounded-lg py-2 text-[11px] font-medium transition sm:flex-row sm:gap-1.5 ${
              activeTab === tab.id
                ? "bg-emerald-600/20 text-emerald-300 ring-1 ring-emerald-500/40"
                : "text-slate-400 hover:bg-slate-900 hover:text-slate-200"
            }`}
          >
            {tab.icon}
            <span>{tab.label}</span>
          </button>
        ))}
      </div>

      {/* Scrollable Body */}
      <div className="flex-1 space-y-4 overflow-y-auto p-4">
        {error && (
          <div className="rounded-xl border border-red-500/40 bg-red-950/40 p-3 text-xs text-red-200">
            <div className="mb-1 flex items-center gap-1.5 font-semibold text-red-300">
              <AlertTriangle className="h-4 w-4" />
              Analysis Error
            </div>
            <p className="leading-relaxed">{error}</p>
          </div>
        )}

        {loading && (
          <div className="rounded-xl border border-emerald-500/30 bg-emerald-950/20 p-4 text-xs text-emerald-200">
            <div className="flex items-center gap-2 font-semibold">
              <RefreshCw className="h-4 w-4 animate-spin text-emerald-400" />
              Querying Copernicus Sentinel-2 L2A &amp; computing NDVI/NDWI...
            </div>
            <p className="mt-1 text-slate-400">
              Applying Earth Search BOA calibration, SCL cloud/shadow masking, 4-zone vectorization, and 12m AB tramlines.
            </p>
          </div>
        )}

        {!analysis && !loading && (
          <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-4 text-xs text-slate-300">
            <p className="font-semibold text-white">Ready to Analyze Field</p>
            <p className="mt-1 leading-relaxed text-slate-400">
              Select a field preset, draw an irregular field boundary on the satellite map, or paste your GeoJSON coordinates, then click{" "}
              <span className="font-semibold text-emerald-300">Analyze Live Sentinel-2</span>.
            </p>
          </div>
        )}

        {analysis && activeTab === "overview" && (
          <>
            {/* Satellite Metadata Card */}
            <div className="rounded-xl border border-emerald-950 bg-slate-950/70 p-3.5">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <h2 className="text-sm font-bold text-white">{fieldMeta.name}</h2>
                  <p className="text-xs text-slate-400">
                    {analysis.field_code} &bull; {fieldMeta.crop_type}
                    {fieldMeta.location ? ` • ${fieldMeta.location}` : ""}
                  </p>
                </div>
                <span
                  className={`shrink-0 rounded-full border px-2.5 py-0.5 text-[10px] font-bold tracking-wide ${
                    analysis.source === "STAC_LIVE"
                      ? "border-emerald-500/40 bg-emerald-500/15 text-emerald-300"
                      : "border-amber-500/40 bg-amber-500/15 text-amber-300"
                  }`}
                >
                  {analysis.source}
                </span>
              </div>

              <div className="mt-3 grid grid-cols-3 gap-2 border-t border-slate-800/80 pt-2.5 text-[11px]">
                <div>
                  <div className="text-slate-500">Observation</div>
                  <div className="font-semibold text-slate-200">{analysis.sensing_date}</div>
                </div>
                <div>
                  <div className="text-slate-500">Satellite</div>
                  <div className="flex items-center gap-1 font-semibold text-slate-200">
                    <Satellite className="h-3 w-3 text-emerald-400" />
                    {analysis.satellite}
                  </div>
                </div>
                <div>
                  <div className="text-slate-500">Cloud Cover</div>
                  <div className="font-semibold text-slate-200">{analysis.cloud_cover_pct}%</div>
                </div>
              </div>

              {analysis.fallback_reason && (
                <div className="mt-2.5 rounded-lg border border-amber-500/30 bg-amber-950/30 px-2.5 py-1.5 text-[11px] text-amber-200">
                  Demo Cache Active: {analysis.fallback_reason}
                </div>
              )}
            </div>

            {/* Spectral KPI Grid */}
            <div className="grid grid-cols-2 gap-2.5">
              <div className="rounded-xl border border-emerald-950 bg-slate-950/70 p-3">
                <div className="text-[11px] text-slate-400">Mean NDVI</div>
                <div className="mt-0.5 text-xl font-bold text-emerald-300">
                  {analysis.stats.mean_ndvi.toFixed(3)}
                </div>
                <div className="mt-0.5 text-[10px] text-slate-500">
                  Min {analysis.stats.min_ndvi.toFixed(3)} &bull; Max {analysis.stats.max_ndvi.toFixed(3)}
                </div>
              </div>

              <div className="rounded-xl border border-emerald-950 bg-slate-950/70 p-3">
                <div className="text-[11px] text-slate-400">Mean NDWI</div>
                <div className="mt-0.5 text-xl font-bold text-sky-300">
                  {analysis.stats.mean_ndwi.toFixed(3)}
                </div>
                <div className="mt-0.5 text-[10px] text-slate-500">
                  Leaf / canopy water index
                </div>
              </div>

              <div className="rounded-xl border border-emerald-950 bg-slate-950/70 p-3">
                <div className="text-[11px] text-slate-400">Total Field Area</div>
                <div className="mt-0.5 text-lg font-bold text-white">
                  {analysis.stats.area_hectares} ha
                </div>
                <div className="mt-0.5 text-[10px] text-slate-500">
                  Perimeter {analysis.stats.perimeter_meters} m
                </div>
              </div>

              <div className="rounded-xl border border-emerald-950 bg-slate-950/70 p-3">
                <div className="text-[11px] text-slate-400">Valid Pixels (10m)</div>
                <div className="mt-0.5 text-lg font-bold text-white">
                  {analysis.stats.total_valid_pixels.toLocaleString()}
                </div>
                <div className="mt-0.5 text-[10px] text-slate-500">
                  NDVI &lt; 0.60: {analysis.stats.stress_zone_pct}%
                </div>
              </div>
            </div>

            {/* Area Breakdown */}
            <div className="rounded-xl border border-emerald-950 bg-slate-950/70 p-3.5">
              <div className="mb-2.5 text-xs font-semibold text-slate-200">
                Agronomic Area Breakdown
              </div>
              <div className="grid grid-cols-3 gap-2 text-center">
                <div className="rounded-lg bg-emerald-950/40 p-2">
                  <div className="text-[10px] text-emerald-300">Healthy (&ge;0.60)</div>
                  <div className="mt-0.5 text-sm font-bold text-white">
                    {analysis.stats.healthy_area_hectares} ha
                  </div>
                </div>
                <div className="rounded-lg bg-amber-950/40 p-2">
                  <div className="text-[10px] text-amber-300">Inspection</div>
                  <div className="mt-0.5 text-sm font-bold text-white">
                    {analysis.stats.inspection_area_hectares} ha
                  </div>
                </div>
                <div className="rounded-lg bg-red-950/40 p-2">
                  <div className="text-[10px] text-red-300">Critical (&lt;0.45)</div>
                  <div className="mt-0.5 text-sm font-bold text-white">
                    {analysis.stats.critical_area_hectares} ha
                  </div>
                </div>
              </div>

              {/* Zone Bar Chart */}
              <div className="mt-3 space-y-2">
                {analysis.management_zones.map((zone) => {
                  const color = ZONE_COLORS[zone.zone_id]?.fill || "#64748b";
                  return (
                    <button
                      key={zone.zone_id}
                      type="button"
                      onClick={() => {
                        onSelectZone(zone.zone_id);
                        onChangeTab("zones");
                      }}
                      className="block w-full text-left"
                    >
                      <div className="mb-1 flex justify-between text-[11px]">
                        <span className="font-medium text-slate-300">{zone.name}</span>
                        <span className="text-slate-400">
                          {zone.hectares} ha ({zone.percentage}%)
                        </span>
                      </div>
                      <div className="h-2 w-full overflow-hidden rounded-full bg-slate-800">
                        <div
                          className="h-full rounded-full transition-all"
                          style={{
                            width: `${Math.max(zone.percentage, zone.hectares > 0 ? 2 : 0)}%`,
                            backgroundColor: color,
                          }}
                        />
                      </div>
                    </button>
                  );
                })}
              </div>
            </div>

            {/* Review-Only Advisory */}
            {analysis.ai_diagnostic && (
              <div className="rounded-xl border border-amber-500/30 bg-amber-950/20 p-3.5 text-xs">
                <div className="mb-1 flex items-center gap-1.5 font-semibold text-amber-300">
                  <ShieldAlert className="h-4 w-4" />
                  {analysis.ai_diagnostic.urgency_level}
                </div>
                <p className="text-slate-300">{analysis.ai_diagnostic.root_cause}</p>
                <ul className="mt-2 list-disc space-y-1 pl-4 text-[11px] text-slate-400">
                  {analysis.ai_diagnostic.action_steps.map((s, idx) => (
                    <li key={idx}>{s}</li>
                  ))}
                </ul>
              </div>
            )}
          </>
        )}

        {analysis && activeTab === "zones" && (
          <div className="space-y-3">
            {selectedZone && (
              <div className="rounded-xl border border-emerald-500/40 bg-slate-950/90 p-3.5">
                <div className="flex items-center justify-between">
                  <span className="text-[11px] font-semibold uppercase tracking-wider text-emerald-400">
                    Selected Zone #{selectedZone.zone_id}
                  </span>
                  <span
                    className={`rounded-full border px-2 py-0.5 text-[10px] font-semibold ${
                      ZONE_COLORS[selectedZone.zone_id]?.badge || ""
                    }`}
                  >
                    NDVI {selectedZone.ndvi_range}
                  </span>
                </div>
                <h3 className="mt-1 text-sm font-bold text-white">{selectedZone.name}</h3>
                <div className="mt-2 grid grid-cols-3 gap-2 text-xs">
                  <div>
                    <div className="text-[10px] text-slate-400">Area</div>
                    <div className="font-semibold text-white">{selectedZone.hectares} ha</div>
                  </div>
                  <div>
                    <div className="text-[10px] text-slate-400">Share</div>
                    <div className="font-semibold text-white">{selectedZone.percentage}%</div>
                  </div>
                  <div>
                    <div className="text-[10px] text-slate-400">Pixels</div>
                    <div className="font-semibold text-white">
                      {selectedZone.pixel_count.toLocaleString()}
                    </div>
                  </div>
                </div>
                <div className="mt-3 rounded-lg bg-slate-900 p-2.5 text-xs text-emerald-200">
                  <span className="font-semibold text-slate-400">Action: </span>
                  {selectedZone.prescription}
                </div>
              </div>
            )}

            <div className="space-y-2">
              {analysis.management_zones.map((z) => {
                const active = selectedZoneId === z.zone_id;
                return (
                  <button
                    key={z.zone_id}
                    type="button"
                    onClick={() => onSelectZone(z.zone_id)}
                    className={`w-full rounded-xl border p-3 text-left transition ${
                      active
                        ? "border-emerald-500 bg-emerald-950/30"
                        : "border-emerald-950 bg-slate-950/70 hover:border-slate-700"
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-2">
                        <span
                          className="h-3 w-3 rounded-sm"
                          style={{ backgroundColor: ZONE_COLORS[z.zone_id]?.fill }}
                        />
                        <span className="text-xs font-semibold text-white">{z.name}</span>
                      </div>
                      <span className="text-xs font-bold text-slate-200">
                        {z.hectares} ha ({z.percentage}%)
                      </span>
                    </div>
                    <div className="mt-1 flex items-center justify-between text-[11px] text-slate-400">
                      <span>NDVI: {z.ndvi_range}</span>
                      <span>{z.pixel_count.toLocaleString()} px</span>
                    </div>
                    <div className="mt-1.5 text-[11px] text-slate-300">{z.prescription}</div>
                  </button>
                );
              })}
            </div>
          </div>
        )}

        {activeTab === "tractor" && (
          <div className="space-y-3">
            <div className="rounded-xl border border-emerald-950 bg-slate-950/70 p-3.5">
              <div className="flex items-center gap-2 text-sm font-bold text-white">
                <Tractor className="h-4 w-4 text-sky-400" />
                AB Tractor Guidance (12m Swath)
              </div>
              <p className="mt-1 text-xs text-slate-400">
                Parallel guidance passes clipped strictly inside the field boundary in a projected metric UTM CRS.
              </p>

              <div className="mt-3 grid grid-cols-2 gap-2.5 text-xs">
                <div className="rounded-lg bg-slate-900/90 p-2.5">
                  <div className="text-[10px] text-slate-400">Pass Spacing</div>
                  <div className="text-sm font-bold text-sky-300">
                    {tramMeta?.spacing_meters ?? 12.0} m
                  </div>
                </div>
                <div className="rounded-lg bg-slate-900/90 p-2.5">
                  <div className="text-[10px] text-slate-400">Guidance Lines</div>
                  <div className="text-sm font-bold text-white">
                    {tramMeta?.total_lines ?? tramlines?.features.length ?? 0} lines
                  </div>
                </div>
                <div className="rounded-lg bg-slate-900/90 p-2.5">
                  <div className="text-[10px] text-slate-400">Orientation</div>
                  <div className="text-sm font-bold text-white">
                    {tramMeta ? `${tramMeta.heading_deg}°` : "Auto"}
                  </div>
                </div>
                <div className="rounded-lg bg-slate-900/90 p-2.5">
                  <div className="text-[10px] text-slate-400">Field / Metric CRS</div>
                  <div className="text-sm font-bold text-white">
                    {analysis?.stats.area_hectares ? `${analysis.stats.area_hectares} ha` : "Ready"}{" "}
                    <span className="text-[10px] text-slate-400">
                      {tramMeta?.metric_crs || ""}
                    </span>
                  </div>
                </div>
              </div>

              {tramMeta && (
                <div className="mt-2.5 text-[11px] text-slate-400">
                  Total pass distance:{" "}
                  <strong className="text-slate-200">
                    {(tramMeta.total_length_meters / 1000).toFixed(2)} km
                  </strong>{" "}
                  ({tramMeta.total_passes} parallel tracks)
                </div>
              )}
            </div>

            <div className="rounded-xl border border-emerald-950 bg-slate-950/70 p-3.5 text-xs">
              <div className="mb-2 flex items-center justify-between font-semibold text-slate-200">
                <span className="flex items-center gap-1.5">
                  <Compass className="h-3.5 w-3.5 text-sky-400" />
                  Guidance Orientation
                </span>
                <button
                  type="button"
                  onClick={() => onChangeTramlineHeading(null)}
                  className={`rounded-md px-2 py-0.5 text-[11px] ${
                    tramlineHeading === null
                      ? "bg-sky-500/20 text-sky-300"
                      : "bg-slate-800 text-slate-400 hover:text-slate-200"
                  }`}
                >
                  Auto Longest Edge
                </button>
              </div>

              <div className="space-y-2">
                <div className="flex items-center justify-between text-[11px] text-slate-400">
                  <span>Manual Bearing (0° N-S to 180°)</span>
                  <span className="font-mono text-slate-200">
                    {tramlineHeading === null ? "Auto" : `${tramlineHeading}°`}
                  </span>
                </div>
                <input
                  type="range"
                  min={0}
                  max={179}
                  step={1}
                  value={tramlineHeading ?? Math.round(tramMeta?.heading_deg ?? 0)}
                  onChange={(e) => onChangeTramlineHeading(Number(e.target.value))}
                  className="w-full accent-sky-400"
                />
              </div>

              <button
                type="button"
                disabled={tramlinesLoading}
                onClick={onRegenerateTramlines}
                className="mt-3 flex w-full items-center justify-center gap-2 rounded-lg bg-sky-600 px-3 py-2 text-xs font-semibold text-white transition hover:bg-sky-500 disabled:opacity-50"
              >
                <RefreshCw className={`h-3.5 w-3.5 ${tramlinesLoading ? "animate-spin" : ""}`} />
                {tramlinesLoading ? "Generating Tramlines..." : "Generate / Refresh 12m Tramlines"}
              </button>
            </div>
          </div>
        )}

        {analysis && activeTab === "scouting" && (
          <div className="space-y-2.5">
            <div className="rounded-xl border border-emerald-950 bg-slate-950/70 p-3 text-xs text-slate-300">
              <div className="font-semibold text-white">Inspection Summary</div>
              <div className="mt-1 flex justify-between text-[11px] text-slate-400">
                <span>Caution Area (Zone 3): {analysis.stats.inspection_area_hectares} ha</span>
                <span>Critical Area (Zone 4): {analysis.stats.critical_area_hectares} ha</span>
              </div>
            </div>

            {analysis.scouting_pins.length === 0 ? (
              <div className="rounded-xl border border-emerald-900/40 bg-emerald-950/20 p-3.5 text-xs text-emerald-200">
                No caution or critical deficit clusters detected in this field.
              </div>
            ) : (
              analysis.scouting_pins.map((pin) => {
                const active = selectedPinNumber === pin.pin_number;
                const isHigh = pin.severity?.toUpperCase() === "HIGH";
                return (
                  <button
                    key={pin.pin_number}
                    type="button"
                    onClick={() => onSelectPin(pin.pin_number)}
                    className={`w-full rounded-xl border p-3 text-left transition ${
                      active
                        ? "border-amber-400 bg-slate-900"
                        : "border-emerald-950 bg-slate-950/70 hover:border-slate-700"
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-bold text-white">
                        Pin #{pin.pin_number}: {pin.title}
                      </span>
                      <span
                        className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${
                          isHigh
                            ? "bg-red-500/20 text-red-300"
                            : "bg-amber-500/20 text-amber-300"
                        }`}
                      >
                        {pin.severity}
                      </span>
                    </div>
                    <p className="mt-1.5 text-[11px] leading-relaxed text-slate-300">
                      {pin.description}
                    </p>
                    <div className="mt-2 font-mono text-[10px] text-slate-500">
                      {pin.coordinates[0].toFixed(6)}, {pin.coordinates[1].toFixed(6)}
                    </div>
                  </button>
                );
              })
            )}
          </div>
        )}

        {activeTab === "export" && (
          <div className="space-y-3">
            <div className="rounded-xl border border-emerald-950 bg-slate-950/70 p-3.5">
              <h3 className="text-sm font-bold text-white">Prescription &amp; GIS Exports</h3>
              <p className="mt-1 text-xs leading-relaxed text-slate-400">
                Download machine-compatible GeoJSON, CSV summary tables, or an ESRI Shapefile ZIP archive (.SHP, .SHX, .DBF, .PRJ + AB tramlines).
              </p>

              {!analysis ? (
                <div className="mt-3 rounded-lg bg-slate-900 p-3 text-xs text-slate-400">
                  Run field analysis first to generate downloadable management zones and prescriptions.
                </div>
              ) : (
                <div className="mt-3 space-y-2.5">
                  <button
                    type="button"
                    disabled={downloading !== null || !analysis.management_zones_geojson}
                    onClick={() => handleDownload("geojson")}
                    className="flex w-full items-center justify-between rounded-xl border border-emerald-800/60 bg-slate-900 px-3.5 py-2.5 text-left text-xs transition hover:border-emerald-500 disabled:opacity-50"
                  >
                    <span className="flex items-center gap-2.5">
                      <FileJson className="h-4 w-4 text-emerald-400" />
                      <span>
                        <div className="font-semibold text-white">Management Zones GeoJSON</div>
                        <div className="text-[11px] text-slate-400">EPSG:4326 FeatureCollection with zone attributes</div>
                      </span>
                    </span>
                    <Download className="h-4 w-4 text-slate-300" />
                  </button>

                  <button
                    type="button"
                    disabled={downloading !== null}
                    onClick={() => handleDownload("csv")}
                    className="flex w-full items-center justify-between rounded-xl border border-emerald-800/60 bg-slate-900 px-3.5 py-2.5 text-left text-xs transition hover:border-emerald-500 disabled:opacity-50"
                  >
                    <span className="flex items-center gap-2.5">
                      <FileSpreadsheet className="h-4 w-4 text-lime-400" />
                      <span>
                        <div className="font-semibold text-white">Prescription Table (CSV)</div>
                        <div className="text-[11px] text-slate-400">Zone acreage, NDVI ranges, and field metrics</div>
                      </span>
                    </span>
                    <Download className="h-4 w-4 text-slate-300" />
                  </button>

                  <button
                    type="button"
                    disabled={downloading !== null || !analysis.management_zones_geojson}
                    onClick={() => handleDownload("shapefile")}
                    className="flex w-full items-center justify-between rounded-xl border border-emerald-800/60 bg-slate-900 px-3.5 py-2.5 text-left text-xs transition hover:border-emerald-500 disabled:opacity-50"
                  >
                    <span className="flex items-center gap-2.5">
                      <FolderArchive className="h-4 w-4 text-sky-400" />
                      <span>
                        <div className="font-semibold text-white">ESRI Shapefile Bundle (.ZIP)</div>
                        <div className="text-[11px] text-slate-400">Includes .SHP, .SHX, .DBF, .PRJ &amp; AB tramlines</div>
                      </span>
                    </span>
                    <Download className="h-4 w-4 text-slate-300" />
                  </button>
                </div>
              )}

              {downloading && (
                <p className="mt-2.5 text-xs text-emerald-300">
                  Preparing {downloading.toUpperCase()} download...
                </p>
              )}
              {downloadMsg && (
                <p className="mt-2.5 rounded-lg bg-emerald-950/60 px-2.5 py-1.5 text-xs text-emerald-300">
                  {downloadMsg}
                </p>
              )}
              {downloadErr && (
                <p className="mt-2.5 rounded-lg bg-red-950/60 px-2.5 py-1.5 text-xs text-red-300">
                  {downloadErr}
                </p>
              )}
            </div>
          </div>
        )}
      </div>
    </aside>
  );
}

