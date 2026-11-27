import csv
import io
import json
import zipfile
from typing import Any, Dict, List, Optional

import shapefile
from shapely.geometry import LineString, MultiLineString, MultiPolygon, Polygon, shape
from shapely.geometry.polygon import orient

_WGS84_PRJ = (
    'GEOGCS["GCS_WGS_1984",'
    'DATUM["D_WGS_1984",'
    'SPHEROID["WGS_1984",6378137.0,298.257223563]],'
    'PRIMEM["Greenwich",0.0],'
    'UNIT["Degree",0.0174532925199433]]'
)


def _polygon_to_shapefile_parts(geom: Any) -> List[List[List[float]]]:
    """
    Convert a Shapely Polygon or MultiPolygon into ESRI Shapefile ring parts.
    Outer rings are oriented clockwise (sign=-1.0), holes counter-clockwise.
    """
    parts: List[List[List[float]]] = []
    polygons = list(geom.geoms) if isinstance(geom, MultiPolygon) else [geom]

    for poly in polygons:
        if not isinstance(poly, Polygon) or poly.is_empty:
            continue
        oriented = orient(poly, sign=-1.0)
        parts.append([[float(x), float(y)] for x, y in oriented.exterior.coords])
        for interior in oriented.interiors:
            parts.append([[float(x), float(y)] for x, y in interior.coords])

    return parts


def export_management_zones_geojson_bytes(
    field_code: str,
    name: str,
    crop_type: str,
    sensing_date: str,
    satellite: str,
    source: str,
    stats: Optional[Dict[str, Any]],
    management_zones: List[Dict[str, Any]],
    management_zones_geojson: Optional[Dict[str, Any]],
) -> bytes:
    """Build a self-contained GeoJSON FeatureCollection with field & zone metadata."""
    zone_lookup = {int(z["zone_id"]): z for z in management_zones}
    raw_features = (management_zones_geojson or {}).get("features", [])

    enriched_features: List[Dict[str, Any]] = []
    for feat in raw_features:
        props = dict(feat.get("properties") or {})
        zone_id = int(props.get("zone_id", 0))
        z_info = zone_lookup.get(zone_id, {})

        enriched_features.append({
            "type": "Feature",
            "geometry": feat.get("geometry"),
            "properties": {
                "field_code": field_code,
                "field_name": name,
                "crop_type": crop_type,
                "sensing_date": sensing_date,
                "zone_id": zone_id,
                "zone_name": props.get("name") or z_info.get("name", f"Zone {zone_id}"),
                "ndvi_range": props.get("ndvi_range") or z_info.get("ndvi_range", ""),
                "hectares": props.get("hectares") if props.get("hectares") is not None else z_info.get("hectares", 0.0),
                "percentage": props.get("percentage") if props.get("percentage") is not None else z_info.get("percentage", 0.0),
                "pixel_count": props.get("pixel_count") if props.get("pixel_count") is not None else z_info.get("pixel_count", 0),
                "prescription": props.get("prescription") or z_info.get("prescription", ""),
            },
        })

    collection = {
        "type": "FeatureCollection",
        "metadata": {
            "field_code": field_code,
            "field_name": name,
            "crop_type": crop_type,
            "sensing_date": sensing_date,
            "satellite": satellite,
            "source": source,
            "stats": stats or {},
            "crs": "EPSG:4326",
        },
        "features": enriched_features,
    }
    return json.dumps(collection, indent=2).encode("utf-8")


def export_prescription_csv_bytes(
    field_code: str,
    name: str,
    crop_type: str,
    sensing_date: str,
    satellite: str,
    source: str,
    stats: Optional[Dict[str, Any]],
    management_zones: List[Dict[str, Any]],
) -> bytes:
    """Generate a UTF-8 CSV prescription summary table per management zone."""
    buf = io.StringIO()
    writer = csv.writer(buf)

    writer.writerow([
        "field_code",
        "field_name",
        "crop_type",
        "sensing_date",
        "satellite",
        "source",
        "zone_id",
        "zone_name",
        "ndvi_range",
        "hectares",
        "percentage",
        "pixel_count",
        "prescription",
        "field_mean_ndvi",
        "field_min_ndvi",
        "field_max_ndvi",
        "field_mean_ndwi",
        "field_area_hectares",
        "total_valid_pixels",
    ])

    stats_dict = stats or {}
    for zone in management_zones:
        writer.writerow([
            field_code,
            name,
            crop_type,
            sensing_date,
            satellite,
            source,
            zone.get("zone_id"),
            zone.get("name"),
            zone.get("ndvi_range"),
            zone.get("hectares"),
            zone.get("percentage"),
            zone.get("pixel_count", 0),
            zone.get("prescription"),
            stats_dict.get("mean_ndvi", ""),
            stats_dict.get("min_ndvi", ""),
            stats_dict.get("max_ndvi", ""),
            stats_dict.get("mean_ndwi", ""),
            stats_dict.get("area_hectares", ""),
            stats_dict.get("total_valid_pixels", ""),
        ])

    return buf.getvalue().encode("utf-8")


def export_shapefile_zip_bytes(
    field_code: str,
    name: str,
    crop_type: str,
    sensing_date: str,
    satellite: str,
    source: str,
    stats: Optional[Dict[str, Any]],
    management_zones: List[Dict[str, Any]],
    management_zones_geojson: Optional[Dict[str, Any]],
    ab_tramlines_geojson: Optional[Dict[str, Any]] = None,
) -> bytes:
    """
    Package management zone polygons (and optional AB tramlines) into an ESRI
    Shapefile ZIP archive containing .shp, .shx, .dbf, and .prj files.
    """
    zone_lookup = {int(z["zone_id"]): z for z in management_zones}
    features = (management_zones_geojson or {}).get("features", [])

    if not features:
        raise ValueError("No management zone polygon features available for Shapefile export.")

    shp_buf = io.BytesIO()
    shx_buf = io.BytesIO()
    dbf_buf = io.BytesIO()

    writer = shapefile.Writer(shp=shp_buf, shx=shx_buf, dbf=dbf_buf, shapeType=shapefile.POLYGON)
    writer.autoBalance = 1
    writer.field("ZONE_ID", "N", size=4)
    writer.field("ZONE_NAME", "C", size=40)
    writer.field("NDVI_RNG", "C", size=20)
    writer.field("AREA_HA", "N", size=12, decimal=2)
    writer.field("PCT_AREA", "N", size=8, decimal=1)
    writer.field("PIXELS", "N", size=10)
    writer.field("RX_ACTION", "C", size=100)
    writer.field("FIELD_CD", "C", size=30)
    writer.field("SENS_DATE", "C", size=16)

    for feat in features:
        geom = shape(feat["geometry"])
        parts = _polygon_to_shapefile_parts(geom)
        if not parts:
            continue

        props = feat.get("properties") or {}
        zone_id = int(props.get("zone_id", 0))
        z_info = zone_lookup.get(zone_id, {})

        writer.poly(parts)
        writer.record(
            zone_id,
            str(props.get("name") or z_info.get("name") or f"Zone {zone_id}")[:40],
            str(props.get("ndvi_range") or z_info.get("ndvi_range") or "")[:20],
            float(props.get("hectares") if props.get("hectares") is not None else z_info.get("hectares", 0.0)),
            float(props.get("percentage") if props.get("percentage") is not None else z_info.get("percentage", 0.0)),
            int(props.get("pixel_count") if props.get("pixel_count") is not None else z_info.get("pixel_count", 0)),
            str(props.get("prescription") or z_info.get("prescription") or "")[:100],
            str(field_code)[:30],
            str(sensing_date)[:16],
        )

    writer.close()

    zip_buf = io.BytesIO()
    with zipfile.ZipFile(zip_buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("management_zones.shp", shp_buf.getvalue())
        zf.writestr("management_zones.shx", shx_buf.getvalue())
        zf.writestr("management_zones.dbf", dbf_buf.getvalue())
        zf.writestr("management_zones.prj", _WGS84_PRJ)

        # Include AB tractor tramlines as an additional Shapefile layer if provided
        tram_features = (ab_tramlines_geojson or {}).get("features", [])
        if tram_features:
            t_shp = io.BytesIO()
            t_shx = io.BytesIO()
            t_dbf = io.BytesIO()
            tw = shapefile.Writer(shp=t_shp, shx=t_shx, dbf=t_dbf, shapeType=shapefile.POLYLINE)
            tw.autoBalance = 1
            tw.field("LINE_ID", "C", size=16)
            tw.field("PASS_NO", "N", size=6)
            tw.field("SPACE_M", "N", size=8, decimal=2)
            tw.field("HEAD_DEG", "N", size=8, decimal=2)
            tw.field("LEN_M", "N", size=10, decimal=2)
            tw.field("METRIC_CRS", "C", size=16)

            for tfeat in tram_features:
                tgeom = shape(tfeat["geometry"])
                lines = (
                    list(tgeom.geoms)
                    if isinstance(tgeom, MultiLineString)
                    else ([tgeom] if isinstance(tgeom, LineString) else [])
                )
                parts = [[[float(x), float(y)] for x, y in ln.coords] for ln in lines if len(ln.coords) >= 2]
                if not parts:
                    continue
                tprops = tfeat.get("properties") or {}
                tw.line(parts)
                tw.record(
                    str(tprops.get("line_id", ""))[:16],
                    int(tprops.get("pass_number", 0)),
                    float(tprops.get("spacing_meters", 12.0)),
                    float(tprops.get("heading_deg", 0.0)),
                    float(tprops.get("length_meters", 0.0)),
                    str(tprops.get("metric_crs", ""))[:16],
                )
            tw.close()

            zf.writestr("ab_tramlines.shp", t_shp.getvalue())
            zf.writestr("ab_tramlines.shx", t_shx.getvalue())
            zf.writestr("ab_tramlines.dbf", t_dbf.getvalue())
            zf.writestr("ab_tramlines.prj", _WGS84_PRJ)

        # Also include CSV summary and metadata JSON inside the bundle
        csv_bytes = export_prescription_csv_bytes(
            field_code=field_code,
            name=name,
            crop_type=crop_type,
            sensing_date=sensing_date,
            satellite=satellite,
            source=source,
            stats=stats,
            management_zones=management_zones,
        )
        zf.writestr("prescription_summary.csv", csv_bytes)
        zf.writestr(
            "metadata.json",
            json.dumps(
                {
                    "field_code": field_code,
                    "field_name": name,
                    "crop_type": crop_type,
                    "sensing_date": sensing_date,
                    "satellite": satellite,
                    "source": source,
                    "crs": "EPSG:4326",
                    "stats": stats or {},
                },
                indent=2,
            ),
        )

    zip_buf.seek(0)
    return zip_buf.getvalue()

