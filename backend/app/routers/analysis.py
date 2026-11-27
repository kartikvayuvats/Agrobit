
import math
import traceback
import numpy as np

from fastapi import APIRouter, HTTPException
from fastapi.responses import Response
from shapely.geometry import Polygon
from typing import Any, Dict, List

from app.config import settings
from app.models.field import (
    FieldAnalysisRequest,
    FieldAnalysisResponse,
    SpectralStats,
    RasterOverlayInfo,
    ManagementZone,
    ScoutingPin,
    AIDiagnosticSummary,
    TramlineRequest,
    PrescriptionExportRequest,
)

from app.services.spectral_math import (
    calculate_ndvi,
    calculate_ndwi,
    compute_spectral_stats,
    compute_management_zones,
    calculate_polygon_metrics,
    generate_mp_synthetic_arrays,
)

from app.services.gis_service import (
    classify_ndvi_array,
    generate_zone_geojson,
    generate_ab_tramlines,
    generate_scouting_pins_from_zones,
)

from app.services.export_service import (
    export_management_zones_geojson_bytes,
    export_prescription_csv_bytes,
    export_shapefile_zip_bytes,
)

from app.services.stac_service import stac_service

from app.services.raster_service import (
    fetch_and_clip_sentinel2_bands,
    generate_ndvi_colored_png_base64,
    generate_ndwi_colored_png_base64,
    calculate_raster_mapbox_bounds,
    calculate_mapbox_image_bounds,
)
from app.services.member4_agronomist import generate_agronomist_diagnosis

router = APIRouter(tags=["Field Analysis"])


# ---------------------------------------------------------
# 1. VALIDATE GEOJSON POLYGON
# ---------------------------------------------------------

def _validate_polygon_coordinates(
    coordinates: List[List[List[float]]]
) -> List[List[float]]:

    if not coordinates or not coordinates[0]:
        raise HTTPException(
            status_code=400,
            detail="Polygon must contain a non-empty exterior ring."
        )

    for ring_idx, ring in enumerate(coordinates):

        ring_label = (
            "exterior ring"
            if ring_idx == 0
            else f"interior ring {ring_idx}"
        )

        if not ring or len(ring) < 4:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Polygon {ring_label} must have at least "
                    "4 coordinate pairs including the closing point."
                )
            )

        for pt_idx, pt in enumerate(ring):

            if len(pt) < 2:
                raise HTTPException(
                    status_code=400,
                    detail=(
                        f"Coordinate {pt_idx} in {ring_label} "
                        "must contain longitude and latitude."
                    )
                )

            lng, lat = pt[0], pt[1]

            if not (
                math.isfinite(lng)
                and math.isfinite(lat)
            ):
                raise HTTPException(
                    status_code=400,
                    detail="Polygon contains non-finite coordinates."
                )

            if not (
                -180 <= lng <= 180
                and -90 <= lat <= 90
            ):
                raise HTTPException(
                    status_code=400,
                    detail="Polygon contains invalid longitude or latitude."
                )

        if ring[0][:2] != ring[-1][:2]:
            raise HTTPException(
                status_code=400,
                detail=f"Polygon {ring_label} must be closed."
            )

    shell = [
        (pt[0], pt[1])
        for pt in coordinates[0]
    ]

    holes = [
        [(pt[0], pt[1]) for pt in ring]
        for ring in coordinates[1:]
    ]

    polygon = Polygon(shell=shell, holes=holes)

    if (
        not polygon.is_valid
        or polygon.is_empty
        or polygon.area <= 0
    ):
        raise HTTPException(
            status_code=400,
            detail="Polygon is invalid or has zero area."
        )

    return coordinates[0]


# ---------------------------------------------------------
# 2. BUILD SPECTRAL VALIDITY MASK
# ---------------------------------------------------------

def _build_spectral_valid_mask(
    red,
    nir,
    swir,
    raster_valid_mask=None,
):
    """
    Create a mask containing only finite, physically
    non-negative reflectance observations.

    This is a screening step, not a replacement for
    verifying the source reflectance calibration.
    """

    red = np.asarray(red, dtype=np.float32)
    nir = np.asarray(nir, dtype=np.float32)
    swir = np.asarray(swir, dtype=np.float32)

    mask = (
        np.isfinite(red)
        & np.isfinite(nir)
        & np.isfinite(swir)
        & (red >= 0)
        & (nir >= 0)
        & (swir >= 0)
    )

    if raster_valid_mask is not None:
        mask &= np.asarray(
            raster_valid_mask,
            dtype=bool
        )

    denominator = nir + red

    mask &= (
        np.isfinite(denominator)
        & (denominator > 1e-6)
    )

    return mask


# ---------------------------------------------------------
# 3. CORE FIELD ANALYSIS PIPELINE
# ---------------------------------------------------------

async def _run_field_analysis_pipeline(
    request: FieldAnalysisRequest,
) -> FieldAnalysisResponse:

    try:

        # STEP 1: VALIDATE FIELD POLYGON

        coords = _validate_polygon_coordinates(
            request.geometry.coordinates
        )

        holes = (
            request.geometry.coordinates[1:]
            if len(request.geometry.coordinates) > 1
            else None
        )

        # STEP 2: FIELD AREA AND PERIMETER

        area_ha, perimeter_m = calculate_polygon_metrics(
            coords,
            holes=holes
        )

        if area_ha <= 0:
            raise HTTPException(
                status_code=400,
                detail="Field area must be greater than zero."
            )

        # STEP 3: CREATE BOUNDING BOX

        lngs = [point[0] for point in coords]
        lats = [point[1] for point in coords]

        bbox = (
            min(lngs),
            min(lats),
            max(lngs),
            max(lats)
        )

        # STEP 4: QUERY SENTINEL-2

        stac_result = stac_service.query_sentinel2_scene(
            bbox=bbox,
            max_cloud=request.max_cloud_cover or 10.0,
            force_cache=request.force_cache
        )

        # STEP 5: INITIALIZE VARIABLES

        valid_mask = None
        analysis_source = "SYNTHETIC_DEMO"
        fallback_reason = None
        clipped_bands = None

        red = None
        nir = None
        swir = None

        # STEP 6: PROCESS SATELLITE DATA

        if stac_result.get("source") == "STAC_LIVE":

            try:

                print("\n--- LIVE SATELLITE PROCESSING ---")

                reflectance_metadata = stac_result.get(
                    "reflectance_metadata",
                    {}
                )

                print(
                    "Reflectance metadata:",
                    reflectance_metadata
                )

                clipped_bands = fetch_and_clip_sentinel2_bands(
                    assets=stac_result.get("assets", {}),
                    polygon_geojson=request.geometry.model_dump(),
                    reflectance_metadata=reflectance_metadata,
                )

                red = clipped_bands["red"]
                nir = clipped_bands["nir"]
                swir = clipped_bands["swir"]

                raster_valid_mask = clipped_bands["valid_mask"]

                # Build stricter spectral mask.

                valid_mask = _build_spectral_valid_mask(
                    red=red,
                    nir=nir,
                    swir=swir,
                    raster_valid_mask=raster_valid_mask,
                )

                valid_count = int(np.sum(valid_mask))
                total_count = int(valid_mask.size)

                print("\n--- SPECTRAL VALIDATION ---")
                print("Total pixels:", total_count)
                print("Raster-valid pixels:", int(np.sum(raster_valid_mask)))
                print("Spectrally valid pixels:", valid_count)

                print(
                    "Red range:",
                    float(np.nanmin(red)),
                    float(np.nanmax(red))
                )

                print(
                    "NIR range:",
                    float(np.nanmin(nir)),
                    float(np.nanmax(nir))
                )

                print(
                    "SWIR range:",
                    float(np.nanmin(swir)),
                    float(np.nanmax(swir))
                )

                # Do not silently switch to synthetic data
                # when live spectral processing is invalid.

                if valid_count == 0:
                    raise HTTPException(
                        status_code=422,
                        detail=(
                            "No valid spectral pixels remain after "
                            "reflectance validation. Check Sentinel-2 "
                            "scale and offset calibration in "
                            "raster_service.py."
                        )
                    )

                if valid_count < 5:
                    raise HTTPException(
                        status_code=422,
                        detail=(
                            "Too few valid satellite pixels for "
                            "reliable field analysis. Check the field "
                            "boundary, image resolution, and calibration."
                        )
                    )

                analysis_source = "STAC_LIVE"

            except HTTPException:
                raise

            except Exception as raster_err:

                traceback.print_exc()

                raise HTTPException(
                    status_code=500,
                    detail=(
                        "Live satellite processing failed. "
                        "No synthetic result was substituted. "
                        f"Reason: {str(raster_err)}"
                    )
                )

        else:

            fallback_reason = stac_result.get(
                "fallback_reason",
                "No usable STAC scene available."
            )

            red, nir, swir = generate_mp_synthetic_arrays(
                height=100,
                width=120
            )

            valid_mask = _build_spectral_valid_mask(
                red,
                nir,
                swir
            )

            if not np.any(valid_mask):
                raise HTTPException(
                    status_code=422,
                    detail="Synthetic demonstration data is invalid."
                )

        # STEP 7: CALCULATE NDVI AND NDWI

        ndvi = calculate_ndvi(
            band_nir=nir,
            band_red=red
        )

        ndwi = calculate_ndwi(
            band_nir=nir,
            band_swir=swir
        )

        # Explicitly exclude invalid pixels.

        ndvi = np.asarray(ndvi, dtype=np.float32)
        ndwi = np.asarray(ndwi, dtype=np.float32)

        ndvi[~valid_mask] = np.nan
        ndwi[~valid_mask] = np.nan

        # STEP 8: SPECTRAL STATISTICS

        stats_dict = compute_spectral_stats(
            ndvi=ndvi,
            ndwi=ndwi,
            total_area_hectares=area_ha,
            perimeter_meters=perimeter_m,
            valid_mask=valid_mask,
        )

        spectral_stats = SpectralStats(
            **stats_dict
        )

        # STEP 9: MANAGEMENT ZONES

        zones_data = compute_management_zones(
            ndvi=ndvi,
            total_area_hectares=area_ha,
            valid_mask=valid_mask,
        )

        management_zones = [
            ManagementZone(**zone)
            for zone in zones_data
        ]

        zone_metadata_map = {
            int(z["zone_id"]): z
            for z in zones_data
        }

        # STEP 10: MANAGEMENT ZONE GEOJSON

        management_zones_geojson = None
        zone_array = None

        if (
            analysis_source == "STAC_LIVE"
            and clipped_bands is not None
        ):

            zone_array = classify_ndvi_array(
                ndvi=ndvi,
                valid_mask=valid_mask,
            )

            management_zones_geojson = generate_zone_geojson(
                zone_array=zone_array,
                transform_affine=clipped_bands["transform"],
                source_crs=clipped_bands["crs"],
                valid_mask=valid_mask,
                zone_metadata=zone_metadata_map,
            )

        # STEP 11: NDVI & NDWI IMAGE OVERLAYS

        png_data_uri = generate_ndvi_colored_png_base64(
            ndvi,
            valid_mask=valid_mask
        )

        ndwi_data_uri = generate_ndwi_colored_png_base64(
            ndwi,
            valid_mask=valid_mask
        )

        if (
            analysis_source == "STAC_LIVE"
            and clipped_bands is not None
        ):

            image_bounds = calculate_raster_mapbox_bounds(
                raster_transform=clipped_bands["transform"],
                shape=clipped_bands["shape"],
                src_crs=clipped_bands["crs"],
            )

        else:

            image_bounds = calculate_mapbox_image_bounds(
                coords
            )

        raster_overlay = RasterOverlayInfo(
            png_url=png_data_uri,
            bounds=image_bounds,
            colormap="RdYlGn"
        )

        ndwi_overlay = RasterOverlayInfo(
            png_url=ndwi_data_uri,
            bounds=image_bounds,
            colormap="RdYlBu"
        )

        # STEP 12: AB TRACTOR GUIDANCE TRAMLINES

        ab_tramlines_geojson = generate_ab_tramlines(
            polygon_geojson=request.geometry.model_dump(),
            spacing_meters=request.tramline_spacing_meters or 12.0,
            heading_deg=request.tramline_heading_deg,
        )
        tramlines_metadata = ab_tramlines_geojson.get("metadata")

        # STEP 13: DETERMINISTIC AGRONOMIC DIAGNOSIS & SCOUTING PINS

        raw_pins, raw_diagnostic = generate_agronomist_diagnosis(
            ndvi=ndvi,
            ndwi=ndwi,
            valid_mask=valid_mask,
            spectral_stats=stats_dict,
            management_zones=zones_data,
            polygon_coords=coords,
            crop_type=request.crop_type or "Soybean",
            analysis_source=analysis_source,
            raster_transform=(
                clipped_bands["transform"]
                if (analysis_source == "STAC_LIVE" and clipped_bands is not None)
                else None
            ),
            raster_crs=(
                clipped_bands["crs"]
                if (analysis_source == "STAC_LIVE" and clipped_bands is not None)
                else None
            ),
            gemini_api_key=settings.GEMINI_API_KEY,
            gemini_model=settings.GEMINI_MODEL,
            gemini_timeout_seconds=settings.GEMINI_TIMEOUT_SECONDS,
        )

        if not raw_pins and analysis_source == "STAC_LIVE" and zone_array is not None:
            raw_pins = generate_scouting_pins_from_zones(
                ndvi=ndvi,
                ndwi=ndwi,
                valid_mask=valid_mask,
                zone_array=zone_array,
                zones_geojson=management_zones_geojson,
                zones_summary=zones_data,
            )

        scouting_pins = [ScoutingPin(**pin) for pin in raw_pins]
        ai_diagnostic = AIDiagnosticSummary(**raw_diagnostic)

        # STEP 14: SATELLITE METADATA

        if analysis_source == "STAC_LIVE":

            sensing_date = stac_result.get(
                "sensing_date",
                "Unknown"
            )

            satellite = stac_result.get(
                "satellite",
                "Copernicus Sentinel-2"
            )

            cloud_cover_pct = stac_result.get(
                "cloud_cover_pct",
                0.0
            )

        else:

            cached_record = stac_result.get(
                "cached_record",
                {}
            )

            sensing_date = cached_record.get(
                "sensing_date",
                "Unknown"
            )

            satellite = "Synthetic Demo - Not Real Satellite Data"

            cloud_cover_pct = cached_record.get(
                "cloud_cover_pct",
                0.0
            )

        # STEP 15: FINAL RESPONSE

        return FieldAnalysisResponse(
            field_code=request.field_code or "MP_DEMO_PARCEL",
            sensing_date=sensing_date,
            satellite=satellite,
            cloud_cover_pct=cloud_cover_pct,
            source=analysis_source,
            fallback_reason=fallback_reason,
            stats=spectral_stats,
            raster_overlay=raster_overlay,
            ndwi_overlay=ndwi_overlay,
            management_zones=management_zones,
            management_zones_geojson=management_zones_geojson,
            scouting_pins=scouting_pins,
            ab_tramlines_geojson=ab_tramlines_geojson,
            tramlines_metadata=tramlines_metadata,
            ai_diagnostic=ai_diagnostic
        )

    except HTTPException:
        raise

    except Exception as e:

        traceback.print_exc()

        raise HTTPException(
            status_code=500,
            detail=f"Satellite analysis failed: {str(e)}"
        )


@router.post(
    "/api/analyze-field",
    response_model=FieldAnalysisResponse
)
async def analyze_field(request: FieldAnalysisRequest):
    return await _run_field_analysis_pipeline(request)


# ---------------------------------------------------------
# 4. DEDICATED GEOSPATIAL & EXPORT ENDPOINTS
# ---------------------------------------------------------

@router.post("/api/management-zones")
async def get_management_zones(request: FieldAnalysisRequest) -> Dict[str, Any]:
    result = await _run_field_analysis_pipeline(request)
    return {
        "field_code": result.field_code,
        "sensing_date": result.sensing_date,
        "source": result.source,
        "management_zones": [z.model_dump() for z in result.management_zones],
        "management_zones_geojson": result.management_zones_geojson,
    }


@router.post("/api/ndvi-ndwi")
async def get_ndvi_ndwi_overlays(request: FieldAnalysisRequest) -> Dict[str, Any]:
    result = await _run_field_analysis_pipeline(request)
    return {
        "field_code": result.field_code,
        "sensing_date": result.sensing_date,
        "satellite": result.satellite,
        "source": result.source,
        "stats": result.stats.model_dump(),
        "ndvi_overlay": result.raster_overlay.model_dump(),
        "ndwi_overlay": result.ndwi_overlay.model_dump() if result.ndwi_overlay else None,
    }


@router.post("/api/tramlines")
async def generate_field_tramlines(request: TramlineRequest) -> Dict[str, Any]:
    try:
        _validate_polygon_coordinates(request.geometry.coordinates)
        return generate_ab_tramlines(
            polygon_geojson=request.geometry.model_dump(),
            spacing_meters=request.spacing_meters,
            heading_deg=request.heading_deg,
            metric_crs=request.metric_crs,
        )
    except HTTPException:
        raise
    except ValueError as err:
        raise HTTPException(status_code=400, detail=str(err))
    except Exception as err:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Tramline generation failed: {str(err)}")


@router.post("/api/scouting-pins")
async def get_scouting_pins(request: FieldAnalysisRequest) -> Dict[str, Any]:
    result = await _run_field_analysis_pipeline(request)
    return {
        "field_code": result.field_code,
        "sensing_date": result.sensing_date,
        "source": result.source,
        "inspection_area_hectares": result.stats.inspection_area_hectares,
        "critical_area_hectares": result.stats.critical_area_hectares,
        "scouting_pins": [p.model_dump() for p in result.scouting_pins],
    }


def _resolve_export_context(payload: PrescriptionExportRequest) -> Dict[str, Any]:
    """Validate and extract export fields from a PrescriptionExportRequest."""
    stats_dict = payload.stats.model_dump() if payload.stats else None
    zones_list = [z.model_dump() for z in payload.management_zones] if payload.management_zones else []
    return {
        "field_code": payload.field_code,
        "name": payload.name,
        "crop_type": payload.crop_type,
        "sensing_date": payload.sensing_date,
        "satellite": payload.satellite,
        "source": payload.source,
        "stats": stats_dict,
        "management_zones": zones_list,
        "management_zones_geojson": payload.management_zones_geojson,
        "ab_tramlines_geojson": payload.ab_tramlines_geojson,
    }


async def _ensure_export_data(payload: PrescriptionExportRequest) -> Dict[str, Any]:
    """
    Use provided analysis results if present; otherwise run live analysis
    from the supplied geometry so standalone export API calls also work.
    """
    if payload.management_zones and payload.management_zones_geojson:
        return _resolve_export_context(payload)

    if payload.geometry is None:
        raise HTTPException(
            status_code=400,
            detail="Provide either analyzed management_zones + management_zones_geojson, or a field geometry."
        )

    analysis = await _run_field_analysis_pipeline(
        FieldAnalysisRequest(
            field_code=payload.field_code,
            name=payload.name,
            crop_type=payload.crop_type,
            geometry=payload.geometry,
            max_cloud_cover=payload.max_cloud_cover or 10.0,
            force_cache=bool(payload.force_cache),
        )
    )
    return {
        "field_code": analysis.field_code,
        "name": payload.name,
        "crop_type": payload.crop_type,
        "sensing_date": analysis.sensing_date,
        "satellite": analysis.satellite,
        "source": analysis.source,
        "stats": analysis.stats.model_dump(),
        "management_zones": [z.model_dump() for z in analysis.management_zones],
        "management_zones_geojson": analysis.management_zones_geojson,
        "ab_tramlines_geojson": payload.ab_tramlines_geojson or analysis.ab_tramlines_geojson,
    }


@router.post("/api/export/geojson")
async def download_geojson_prescription(payload: PrescriptionExportRequest):
    try:
        ctx = await _ensure_export_data(payload)
        content = export_management_zones_geojson_bytes(
            field_code=ctx["field_code"],
            name=ctx["name"],
            crop_type=ctx["crop_type"],
            sensing_date=ctx["sensing_date"],
            satellite=ctx["satellite"],
            source=ctx["source"],
            stats=ctx["stats"],
            management_zones=ctx["management_zones"],
            management_zones_geojson=ctx["management_zones_geojson"],
        )
        filename = f"{ctx['field_code']}_management_zones.geojson"
        return Response(
            content=content,
            media_type="application/geo+json",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )
    except HTTPException:
        raise
    except Exception as err:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"GeoJSON export failed: {str(err)}")


@router.post("/api/export/csv")
async def download_csv_prescription(payload: PrescriptionExportRequest):
    try:
        ctx = await _ensure_export_data(payload)
        if not ctx["management_zones"]:
            raise HTTPException(status_code=400, detail="No management zones available for CSV export.")
        content = export_prescription_csv_bytes(
            field_code=ctx["field_code"],
            name=ctx["name"],
            crop_type=ctx["crop_type"],
            sensing_date=ctx["sensing_date"],
            satellite=ctx["satellite"],
            source=ctx["source"],
            stats=ctx["stats"],
            management_zones=ctx["management_zones"],
        )
        filename = f"{ctx['field_code']}_prescription.csv"
        return Response(
            content=content,
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )
    except HTTPException:
        raise
    except Exception as err:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"CSV export failed: {str(err)}")


@router.post("/api/export/shapefile")
async def download_shapefile_prescription(payload: PrescriptionExportRequest):
    try:
        ctx = await _ensure_export_data(payload)
        content = export_shapefile_zip_bytes(
            field_code=ctx["field_code"],
            name=ctx["name"],
            crop_type=ctx["crop_type"],
            sensing_date=ctx["sensing_date"],
            satellite=ctx["satellite"],
            source=ctx["source"],
            stats=ctx["stats"],
            management_zones=ctx["management_zones"],
            management_zones_geojson=ctx["management_zones_geojson"],
            ab_tramlines_geojson=ctx["ab_tramlines_geojson"],
        )
        filename = f"{ctx['field_code']}_shapefile.zip"
        return Response(
            content=content,
            media_type="application/zip",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )
    except HTTPException:
        raise
    except ValueError as err:
        raise HTTPException(status_code=400, detail=str(err))
    except Exception as err:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Shapefile export failed: {str(err)}")
