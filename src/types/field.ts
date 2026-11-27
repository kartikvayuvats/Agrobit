import type { Feature, FeatureCollection, LineString, MultiLineString, Polygon } from "geojson";

export type PolygonFeature = Feature<Polygon>;

export interface ParcelMetrics {
  areaHectares: number;
  perimeterMeters: number;
  vertexCount: number;
  centroid: [number, number];
  coordinates: number[][][];
}

export interface LayerVisibility {
  satellite: boolean;
  ndvi: boolean;
  tramlines: boolean;
  ndviOpacity: number;
  is3dEarth: boolean;
}

export type NdviImageBounds = [
  [number, number],
  [number, number],
  [number, number],
  [number, number]
];

export type NdviOverlaySource =
  | { kind: "raster"; tiles: string[]; tileSize?: number; bounds?: [number, number, number, number] }
  | { kind: "image"; url: string; coordinates: NdviImageBounds };

export type TramlinesGeoJson = FeatureCollection<LineString | MultiLineString>;
export type AnalysisSource = "STAC_LIVE" | "SYNTHETIC_DEMO" | "MOCK_PREVIEW";

export interface SpectralStats {
  mean_ndvi: number;
  min_ndvi: number;
  max_ndvi: number;
  mean_ndwi: number;
  stress_zone_pct: number;
  area_hectares: number;
  perimeter_meters: number;
}

export interface ManagementZone {
  zone_id: number;
  name: string;
  ndvi_range: string;
  hectares: number;
  percentage: number;
  prescription: string;
}

export interface ScoutingPin {
  id?: string;
  pin_number: number;
  pin_type: string;
  severity: string;
  coordinates: [number, number];
  title: string;
  description: string;
  estimated_loss_usd: number | null;
  loss_percentage: number | null;
  origin?: "ANALYSIS" | "DATABASE";
  is_resolved?: boolean;
}

export interface AIDiagnosticSummary {
  root_cause: string;
  urgency_level: string;
  action_steps: string[];
  equipment_override_command: string;
  projected_loss_usd: number | null;
  diagnostic_source?: "DETERMINISTIC" | "GEMINI_2_5_FLASH";
}

export interface BackendFieldAnalysisResponse {
  field_code: string;
  sensing_date: string;
  satellite: string;
  cloud_cover_pct: number;
  source: "STAC_LIVE" | "SYNTHETIC_DEMO";
  fallback_reason: string | null;
  stats: SpectralStats;
  raster_overlay: { png_url: string; bounds: NdviImageBounds; colormap: string };
  management_zones: ManagementZone[];
  scouting_pins: ScoutingPin[];
  ab_tramlines_geojson: TramlinesGeoJson | null;
  ai_diagnostic: AIDiagnosticSummary | null;
}

export interface AnalyzeFieldRequest {
  geometry: Polygon;
  field_code?: string;
  name?: string;
  crop_type?: string;
  max_cloud_cover?: number;
  force_cache?: boolean;
}

/** Normalized data used by the existing map and HUD. */
export interface AnalyzeFieldResponse {
  field_code: string;
  ndvi: NdviOverlaySource | null;
  tramlines: TramlinesGeoJson | null;
  diagnosis: AgronomistDiagnosis | null;
  stats: SpectralStats | null;
  management_zones: ManagementZone[];
  scouting_pins: ScoutingPin[];
  source: AnalysisSource;
  fallback_reason: string | null;
  sensing_date?: string;
  satellite?: string;
  cloud_cover_pct?: number;
}

export interface AgronomistDiagnosis {
  summary: string;
  recommendations: string[];
  ndviMean: number | null;
  stressLevel: string;
  projectedLossUsd: number | null;
  equipmentOverrideCommand: string;
  diagnosticSource: "DETERMINISTIC" | "GEMINI_2_5_FLASH";
}

export interface ParcelPinResponse {
  field_code: string;
  source: "SUPABASE_POSTGIS" | "LOCAL_FALLBACK";
  count: number;
  pins: Array<{
    id?: string;
    pin_number: number;
    pin_type: string;
    severity: string;
    coordinates: [number, number];
    title?: string | null;
    notes?: string | null;
    estimated_loss_usd?: number | null;
    is_resolved?: boolean;
  }>;
}

export type AnalysisStatus = "idle" | "loading" | "success" | "error";
