import io
from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from app.config import settings
from app.models.field import FieldAnalysisRequest, GeoJSONPolygon
from app.routers.analysis import _validate_polygon_coordinates
from app.services.spectral_math import (
    calculate_ndvi,
    compute_management_zones,
    calculate_polygon_metrics,
    generate_mp_synthetic_arrays,
)
from app.services.ag_algorithms import export_management_zones_shapefile_zip

router = APIRouter(tags=["Prescription Export"])


def _build_shapefile_response(request: FieldAnalysisRequest) -> StreamingResponse:
    coords = _validate_polygon_coordinates(request.geometry.coordinates)
    holes = request.geometry.coordinates[1:] if len(request.geometry.coordinates) > 1 else None
    area_ha, _ = calculate_polygon_metrics(coords, holes=holes)

    red, nir, _ = generate_mp_synthetic_arrays(height=100, width=120)
    ndvi = calculate_ndvi(band_nir=nir, band_red=red)
    zones = compute_management_zones(ndvi=ndvi, total_area_hectares=area_ha if area_ha > 0 else 81.6)

    field_code = (request.field_code or "MP_DEMO_PARCEL").replace(" ", "_")
    zip_bytes = export_management_zones_shapefile_zip(
        polygon_geojson=request.geometry.model_dump(),
        field_code=field_code,
        management_zones=zones,
    )

    return StreamingResponse(
        io.BytesIO(zip_bytes),
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{field_code}_prescription.zip"'},
    )


@router.post("/api/download-shapefile")
async def download_shapefile_post(request: FieldAnalysisRequest):
    """Export variable-rate management zones as a tractor-ready ESRI Shapefile (.zip)."""
    return _build_shapefile_response(request)


@router.get("/api/download-shapefile")
async def download_shapefile_get():
    """Quick 1-click ESRI Shapefile (.zip) download using the illustrative Bhopal demo parcel."""
    demo_req = FieldAnalysisRequest(
        field_code="MP_DEMO_PARCEL",
        geometry=GeoJSONPolygon(type="Polygon", coordinates=[settings.MP_DEMO_BHOPAL_COORDINATES]),
    )
    return _build_shapefile_response(demo_req)
