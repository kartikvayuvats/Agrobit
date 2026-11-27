import math
from fastapi import APIRouter, HTTPException
from shapely.geometry import Polygon
from typing import Dict, Any, List
from app.models.field import (
    FieldAnalysisRequest,
    FieldAnalysisResponse,
    SpectralStats,
    RasterOverlayInfo,
    ManagementZone,
    ScoutingPin,
    AIDiagnosticSummary,
)
from app.services.spectral_math import (
    calculate_ndvi,
    calculate_ndwi,
    compute_spectral_stats,
    compute_management_zones,
    calculate_polygon_metrics,
    generate_mp_synthetic_arrays,
)
from app.services.stac_service import stac_service
from app.services.raster_service import (
    fetch_and_clip_sentinel2_bands,
    generate_ndvi_colored_png_base64,
    calculate_raster_mapbox_bounds,
    calculate_mapbox_image_bounds,
)

router = APIRouter(tags=["Field Analysis"])


def _validate_polygon_coordinates(coordinates: List[List[List[float]]]) -> List[List[float]]:
    """Validate GeoJSON Polygon exterior and interior rings, coordinate bounds, closure, and geometry."""
    if not coordinates or not coordinates[0]:
        raise HTTPException(status_code=400, detail="Polygon must contain a non-empty exterior ring.")

    for ring_idx, ring in enumerate(coordinates):
        ring_label = "exterior ring" if ring_idx == 0 else f"interior ring {ring_idx}"
        if not ring or len(ring) < 4:
            raise HTTPException(
                status_code=400,
                detail=f"Polygon {ring_label} must have at least 4 coordinate pairs (including the closing point)."
            )

        for pt_idx, pt in enumerate(ring):
            if len(pt) < 2:
                raise HTTPException(
                    status_code=400,
                    detail=f"Coordinate at index {pt_idx} in {ring_label} must have [longitude, latitude]."
                )
            lng, lat = pt[0], pt[1]
            if not (math.isfinite(lng) and math.isfinite(lat)):
                raise HTTPException(
                    status_code=400,
                    detail=f"Coordinate at index {pt_idx} in {ring_label} contains non-finite values."
                )
            if not (-180.0 <= lng <= 180.0) or not (-90.0 <= lat <= 90.0):
                raise HTTPException(
                    status_code=400,
                    detail=f"Coordinate at index {pt_idx} in {ring_label} ({lng}, {lat}) is outside valid longitude [-180, 180] or latitude [-90, 90] ranges."
                )

        if ring[0][0] != ring[-1][0] or ring[0][1] != ring[-1][1]:
            raise HTTPException(
                status_code=400,
                detail=f"Polygon {ring_label} must be closed (first and last coordinates must match)."
            )

    shell = [(pt[0], pt[1]) for pt in coordinates[0]]
    holes = [[(pt[0], pt[1]) for pt in hole] for hole in coordinates[1:]]
    poly = Polygon(shell=shell, holes=holes)
    if not poly.is_valid or poly.area <= 0:
        raise HTTPException(
            status_code=400,
            detail="Polygon geometry is invalid or has zero area (check for self-intersections, collinear points, or invalid holes)."
        )

    return coordinates[0]


@router.post("/api/analyze-field", response_model=FieldAnalysisResponse)
async def analyze_field(request: FieldAnalysisRequest):
    """
    Core Pipeline Endpoint owned by Member 2:
    1. Validates polygon boundary coordinates from Member 1.
    2. Calculates perimeter (m) and acreage (ha).
    3. Queries Sentinel-2 STAC orbit data (with automatic 3s timeout fallback).
    4. Computes NDVI and NDWI arrays via NumPy.
    5. Color-maps NDVI with scientific RdYlGn ramp into transparent PNG for Mapbox.
    6. Clusters acreage into 4 Management Zones for Member 3.
    7. Emits structured diagnostic hooks and scouting flags for Member 4.
    """
    try:
        # Validate and extract exterior ring coordinates [lng, lat] and optional interior holes
        coords = _validate_polygon_coordinates(request.geometry.coordinates)
        holes = request.geometry.coordinates[1:] if len(request.geometry.coordinates) > 1 else None

        # 1. Calculate Field Geometry Metrics (area excludes interior holes)
        area_ha, perimeter_m = calculate_polygon_metrics(coords, holes=holes)

        # 2. Bounding Box for Satellite STAC Search
        lngs = [pt[0] for pt in coords]
        lats = [pt[1] for pt in coords]
        bbox = (min(lngs), min(lats), max(lngs), max(lats))

        # 3. Query Satellite Scene (with 3-second resilient fallback)
        stac_result = stac_service.query_sentinel2_scene(
            bbox=bbox,
            max_cloud=request.max_cloud_cover or 10.0,
            force_cache=request.force_cache
        )

        # 4. Read and clip real STAC rasters when available; otherwise use explicit synthetic demo fallback
        valid_mask = None
        analysis_source = "SYNTHETIC_DEMO"
        fallback_reason = None
        clipped_bands = None

        if stac_result.get("source") == "STAC_LIVE":
            try:
                clipped_bands = fetch_and_clip_sentinel2_bands(
                    assets=stac_result.get("assets", {}),
                    polygon_geojson=request.geometry.model_dump(),
                )
                red = clipped_bands["red"]
                nir = clipped_bands["nir"]
                swir = clipped_bands["swir"]
                valid_mask = clipped_bands["valid_mask"]
                analysis_source = "STAC_LIVE"
            except Exception as raster_err:
                # Explicit fallback to synthetic demo data on raster read/clip/alignment failure
                print(f"[TerraLens] Real raster processing failed ({raster_err}); using SYNTHETIC_DEMO fallback.")
                fallback_reason = f"Raster processing failed: {raster_err}"
                red, nir, swir = generate_mp_synthetic_arrays(height=100, width=120)
        else:
            fallback_reason = stac_result.get("fallback_reason", "No usable STAC scene available")
            red, nir, swir = generate_mp_synthetic_arrays(height=100, width=120)

        ndvi = calculate_ndvi(band_nir=nir, band_red=red)
        ndwi = calculate_ndwi(band_nir=nir, band_swir=swir)

        # 5. Compute Stats & Zonal Breakdown (excluding masked/nodata pixels)
        stats_dict = compute_spectral_stats(
            ndvi=ndvi,
            ndwi=ndwi,
            total_area_hectares=area_ha if area_ha > 0 else 184.2,
            perimeter_meters=perimeter_m if perimeter_m > 0 else 2743.0,
            valid_mask=valid_mask,
        )
        spectral_stats = SpectralStats(**stats_dict)

        zones_data = compute_management_zones(
            ndvi=ndvi,
            total_area_hectares=spectral_stats.area_hectares,
            valid_mask=valid_mask,
        )
        management_zones = [ManagementZone(**z) for z in zones_data]

        # 6. Generate Georeferenced Color-Ramped Overlay for Mapbox
        png_data_uri = generate_ndvi_colored_png_base64(ndvi, valid_mask=valid_mask)
        if analysis_source == "STAC_LIVE" and clipped_bands is not None:
            image_bounds = calculate_raster_mapbox_bounds(
                raster_transform=clipped_bands["transform"],
                shape=clipped_bands["shape"],
                src_crs=clipped_bands["crs"],
            )
        else:
            image_bounds = calculate_mapbox_image_bounds(coords)

        raster_overlay = RasterOverlayInfo(
            png_url=png_data_uri,
            bounds=image_bounds,
            colormap="RdYlGn"
        )

        # 7. Scouting Pins (Linear drip choke and nutrient deficiency)
        cached_record = stac_result.get("cached_record", {})
        raw_pins = cached_record.get("scouting_pins", [
            {
                "pin_number": 1,
                "pin_type": "DRIP_CHOKE",
                "severity": "HIGH",
                "coordinates": [round(min(lngs) + (max(lngs) - min(lngs)) * 0.75, 4), round(min(lats) + (max(lats) - min(lats)) * 0.40, 4)],
                "title": "Sub-Surface Drip Line Deficit",
                "description": "Linear spectral deficit on lateral run #4. NDWI down 28%.",
                "estimated_loss_usd": -9450,
                "loss_percentage": -14.2
            }
        ])
        scouting_pins = [ScoutingPin(**p) for p in raw_pins]

        # 8. AI Agronomist Diagnostic Hook (Member 4 integration)
        ai_diagnostic = AIDiagnosticSummary(
            root_cause="Lateral drip irrigation valve obstruction causing acute canopy dehydration.",
            urgency_level="CRITICAL (Action required within 36 hours)",
            action_steps=[
                "Deploy technician to coordinates [23.2590° N, 77.4148° E]",
                "Inspect lateral manifold #4 for calcium sediment blockage",
                "Flush line and execute variable rate +25% water override"
            ],
            equipment_override_command="ISOBUS: APPLY_RATE_BOOST(ZONE_4, 1.25)",
            projected_loss_usd=-9450.0
        )

        if analysis_source == "STAC_LIVE":
            sensing_date = stac_result.get("sensing_date", "2026-11-12")
            satellite = stac_result.get("satellite", "Copernicus Sentinel-2B")
            cloud_cover_pct = stac_result.get("cloud_cover_pct", 1.4)
        else:
            cached_record = stac_result.get("cached_record", {})
            sensing_date = cached_record.get("sensing_date", "2026-11-12")
            satellite = "Synthetic Demo (Illustrative MP - Not Real Satellite Data)"
            cloud_cover_pct = cached_record.get("cloud_cover_pct", 0.0)

        return FieldAnalysisResponse(
            field_code=request.field_code or "MP_DEMO_PARCEL",
            sensing_date=sensing_date,
            satellite=satellite,
            cloud_cover_pct=cloud_cover_pct,
            source=analysis_source,
            fallback_reason=fallback_reason,
            stats=spectral_stats,
            raster_overlay=raster_overlay,
            management_zones=management_zones,
            scouting_pins=scouting_pins,
            ai_diagnostic=ai_diagnostic
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Satellite analysis failed: {str(e)}")
