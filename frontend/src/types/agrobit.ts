export interface GeoJSONPolygon {
  type: "Polygon";
  coordinates: number[][][];
}

export interface GeoJSONFeature<G = Record<string, unknown>, P = Record<string, unknown>> {
  type: "Feature";
  geometry: G;
  properties: P;
}

export interface GeoJSONFeatureCollection<G = Record<string, unknown>, P = Record<string, unknown>> {
  type: "FeatureCollection";
  metadata?: Record<string, unknown>;
  features: GeoJSONFeature<G, P>[];
}

export interface FieldAnalysisRequest {
  field_code: string;
  name: string;
  crop_type: string;
  geometry: GeoJSONPolygon;
  max_cloud_cover: number;
  force_cache?: boolean;
  tramline_spacing_meters?: number;
  tramline_heading_deg?: number | null;
}

export interface SpectralStats {
  mean_ndvi: number;
  min_ndvi: number;
  max_ndvi: number;
  mean_ndwi: number;
  stress_zone_pct: number;
  area_hectares: number;
  perimeter_meters: number;
  total_valid_pixels: number;
  healthy_area_hectares: number;
  inspection_area_hectares: number;
  critical_area_hectares: number;
}

export interface RasterOverlayInfo {
  png_url: string;
  bounds: number[][];
  colormap: string;
}

export interface ManagementZone {
  zone_id: number;
  name: string;
  ndvi_range: string;
  hectares: number;
  percentage: number;
  prescription: string;
  pixel_count: number;
}

export interface ScoutingPin {
  pin_number: number;
  pin_type: string;
  severity: string;
  coordinates: [number, number];
  title: string;
  description: string;
  estimated_loss_usd: number | null;
  loss_percentage: number | null;
}

export interface AIDiagnosticSummary {
  root_cause: string;
  urgency_level: string;
  action_steps: string[];
  equipment_override_command: string;
  diagnostic_source?: string;
  projected_loss_usd: number | null;
}

export interface TramlinesMetadata {
  spacing_meters: number;
  heading_deg: number;
  metric_crs: string;
  total_passes: number;
  total_lines: number;
  total_length_meters: number;
}

export interface FieldAnalysisResponse {
  field_code: string;
  sensing_date: string;
  satellite: string;
  cloud_cover_pct: number;
  source: "STAC_LIVE" | "SYNTHETIC_DEMO" | string;
  fallback_reason: string | null;
  stats: SpectralStats;
  raster_overlay: RasterOverlayInfo;
  ndwi_overlay: RasterOverlayInfo | null;
  management_zones: ManagementZone[];
  management_zones_geojson: GeoJSONFeatureCollection | null;
  scouting_pins: ScoutingPin[];
  ab_tramlines_geojson: GeoJSONFeatureCollection | null;
  tramlines_metadata: TramlinesMetadata | null;
  ai_diagnostic: AIDiagnosticSummary | null;
}

export interface HealthResponse {
  status: string;
  service: string;
  version: string;
  satellite_pipeline: string;
  stac_endpoint: string;
  cache_resilience: string;
}

export interface FieldPreset {
  id: string;
  field_code: string;
  name: string;
  location: string;
  crop_type: string;
  geometry: GeoJSONPolygon;
  center: [number, number];
  zoom: number;
}

export interface RegionBookmark {
  id: string;
  label: string;
  subtitle: string;
  center: [number, number];
  zoom: number;
}

