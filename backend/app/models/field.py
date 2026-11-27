from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field


class GeoJSONPolygon(BaseModel):
    """GeoJSON Polygon Geometry definition."""
    type: str = Field(default="Polygon", description="Must be 'Polygon'")
    coordinates: List[List[List[float]]] = Field(
        ...,
        description="List of linear rings. The first ring is the exterior boundary as [lng, lat] pairs."
    )


class FieldAnalysisRequest(BaseModel):
    """Payload received from frontend or seeded parcels."""
    field_code: Optional[str] = Field(default="MP_DEMO_PARCEL", description="Field identifier")
    name: Optional[str] = Field(default="Illustrative Bhopal Demo Parcel", description="Human-readable field name")
    crop_type: Optional[str] = Field(default="Soybean", description="Crop planted in parcel")
    geometry: GeoJSONPolygon = Field(..., description="GeoJSON Polygon boundary")
    max_cloud_cover: Optional[float] = Field(default=10.0, description="Max acceptable cloud cover %")
    force_cache: Optional[bool] = Field(default=False, description="Force offline cache usage for instant demo")
    tramline_spacing_meters: Optional[float] = Field(default=12.0, description="AB tramline spacing in meters")
    tramline_heading_deg: Optional[float] = Field(default=None, description="Optional compass heading (0-180 deg clockwise from North)")


class SpectralStats(BaseModel):
    """Multispectral summary computed via Rasterio & NumPy."""
    mean_ndvi: float = Field(..., description="Average Normalized Difference Vegetation Index")
    min_ndvi: float = Field(..., description="Minimum NDVI within boundary")
    max_ndvi: float = Field(..., description="Maximum NDVI within boundary")
    mean_ndwi: float = Field(..., description="Average Normalized Difference Water Index")
    stress_zone_pct: float = Field(..., description="Percentage of parcel acreage experiencing stress (NDVI < 0.60)")
    area_hectares: float = Field(..., description="Total parcel area in hectares")
    perimeter_meters: float = Field(..., description="Total boundary perimeter in meters")
    total_valid_pixels: int = Field(default=0, description="Total valid satellite pixels inside field boundary")
    healthy_area_hectares: float = Field(default=0.0, description="Zone 1 + Zone 2 area in hectares (NDVI >= 0.60)")
    inspection_area_hectares: float = Field(default=0.0, description="Zone 3 caution area requiring inspection in hectares")
    critical_area_hectares: float = Field(default=0.0, description="Zone 4 critical area flagged for investigation in hectares")


class RasterOverlayInfo(BaseModel):
    """Georeferenced PNG overlay for MapLibre/Mapbox client."""
    png_url: str = Field(..., description="URL or data URI of the color-ramped raster PNG")
    bounds: List[List[float]] = Field(
        ...,
        description="4-corner coordinates [[top-left], [top-right], [bottom-right], [bottom-left]] for ImageSource"
    )
    colormap: str = Field(default="RdYlGn", description="Scientific color ramp used")


class ManagementZone(BaseModel):
    """Zone summary for tractor prescription & Shapefile bundling."""
    zone_id: int
    name: str
    ndvi_range: str
    hectares: float
    percentage: float
    prescription: str
    pixel_count: int = 0


class ScoutingPin(BaseModel):
    """Anomaly pinpoint for Member 1's HUD and Member 4's Agronomist."""
    pin_number: int
    pin_type: str
    severity: str
    coordinates: List[float] = Field(..., description="[longitude, latitude]")
    title: str
    description: str
    estimated_loss_usd: Optional[float] = Field(
        default=None,
        description="Nullable estimated financial loss in USD (null when crop yield/price inputs are unavailable)"
    )
    loss_percentage: Optional[float] = Field(
        default=None,
        description="Nullable estimated yield loss percentage (null when baseline inputs are unavailable)"
    )


class AIDiagnosticSummary(BaseModel):
    """Structured Agronomist interpretation from Member 4."""
    root_cause: str
    urgency_level: str
    action_steps: List[str]
    equipment_override_command: str
    diagnostic_source: str = Field(default="DETERMINISTIC", description="DETERMINISTIC or GEMINI_2_5_FLASH")
    projected_loss_usd: Optional[float] = Field(
        default=None,
        description="Nullable projected financial loss in USD (null when crop yield/price inputs are unavailable)"
    )


class FieldAnalysisResponse(BaseModel):
    """Complete response returned to Member 1 and synced with Member 5's PostGIS."""
    field_code: str
    sensing_date: str
    satellite: str
    cloud_cover_pct: float
    source: str = Field(..., description="'STAC_LIVE' or 'SYNTHETIC_DEMO'")
    fallback_reason: Optional[str] = Field(
        default=None,
        description="Brief explanation when source is 'SYNTHETIC_DEMO', or null when 'STAC_LIVE'"
    )
    stats: SpectralStats
    raster_overlay: RasterOverlayInfo
    ndwi_overlay: Optional[RasterOverlayInfo] = None
    management_zones: List[ManagementZone]
    management_zones_geojson: Optional[Dict[str, Any]] = None
    scouting_pins: List[ScoutingPin]
    ab_tramlines_geojson: Optional[Dict[str, Any]] = None
    tramlines_metadata: Optional[Dict[str, Any]] = None
    ai_diagnostic: Optional[AIDiagnosticSummary] = None


class TramlineRequest(BaseModel):
    """Request payload for standalone AB tractor guidance tramline generation."""
    geometry: GeoJSONPolygon
    spacing_meters: float = Field(default=12.0, gt=0.0, le=200.0)
    heading_deg: Optional[float] = Field(default=None, description="Compass bearing clockwise from North (0-180 deg)")
    metric_crs: Optional[str] = Field(default=None, description="Optional projected metric EPSG code")


class PrescriptionExportRequest(BaseModel):
    """Request payload for GeoJSON, CSV, or Shapefile ZIP prescription exports."""
    field_code: str = "FIELD_01"
    name: str = "Agricultural Field"
    crop_type: str = "Crop"
    sensing_date: str = "Unknown"
    satellite: str = "Copernicus Sentinel-2"
    source: str = "STAC_LIVE"
    geometry: Optional[GeoJSONPolygon] = None
    stats: Optional[SpectralStats] = None
    management_zones: Optional[List[ManagementZone]] = None
    management_zones_geojson: Optional[Dict[str, Any]] = None
    ab_tramlines_geojson: Optional[Dict[str, Any]] = None
    max_cloud_cover: Optional[float] = 10.0
    force_cache: Optional[bool] = False
