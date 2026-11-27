import io
import math
import zipfile
import shapefile
from typing import Dict, Any, List, Optional
from shapely.geometry import Polygon, LineString, MultiLineString, box, mapping
from shapely.ops import transform as shapely_transform
from shapely.affinity import rotate as shapely_rotate
from pyproj import CRS, Transformer


def _get_utm_crs(lng: float, lat: float) -> CRS:
    """Determine the appropriate WGS84 UTM CRS for metric agricultural calculations."""
    zone = int((lng + 180.0) / 6.0) + 1
    epsg_code = (32700 if lat < 0 else 32600) + zone
    return CRS.from_epsg(epsg_code)


def _longest_edge_angle_deg(poly: Polygon) -> float:
    """Compute the angle (in degrees) of the longest edge of the polygon's minimum rotated rectangle."""
    rect = poly.minimum_rotated_rectangle
    coords = list(rect.exterior.coords)
    if len(coords) < 4:
        return 0.0

    best_len = -1.0
    best_angle = 0.0
    for i in range(len(coords) - 1):
        dx = coords[i + 1][0] - coords[i][0]
        dy = coords[i + 1][1] - coords[i][1]
        length = math.hypot(dx, dy)
        if length > best_len:
            best_len = length
            best_angle = math.degrees(math.atan2(dy, dx))
    return best_angle


def generate_ab_tramlines(
    polygon_geojson: Dict[str, Any],
    spacing_meters: float = 12.0,
) -> Dict[str, Any]:
    """
    Generate parallel equipment guidance passes (AB tramlines) spaced `spacing_meters`
    apart (default 12m spray boom width) aligned to the field's longest edge.
    Returns a GeoJSON FeatureCollection in EPSG:4326.
    """
    coordinates = polygon_geojson.get("coordinates", [])
    if not coordinates or not coordinates[0]:
        return {"type": "FeatureCollection", "features": []}

    shell = [(pt[0], pt[1]) for pt in coordinates[0]]
    holes = [[(pt[0], pt[1]) for pt in hole] for hole in coordinates[1:]]
    wgs84_poly = Polygon(shell=shell, holes=holes)

    centroid = wgs84_poly.centroid
    utm_crs = _get_utm_crs(centroid.x, centroid.y)

    to_utm = Transformer.from_crs("EPSG:4326", utm_crs, always_xy=True).transform
    to_wgs84 = Transformer.from_crs(utm_crs, "EPSG:4326", always_xy=True).transform

    utm_poly = shapely_transform(to_utm, wgs84_poly)
    if utm_poly.is_empty:
        return {"type": "FeatureCollection", "features": []}

    utm_centroid = utm_poly.centroid
    angle_deg = _longest_edge_angle_deg(utm_poly)

    # Rotate field so its longest edge is horizontal, generate 12m passes, then rotate back
    rotated_poly = shapely_rotate(utm_poly, -angle_deg, origin=utm_centroid)
    minx, miny, maxx, maxy = rotated_poly.bounds

    features: List[Dict[str, Any]] = []
    pass_number = 1
    y = miny + (spacing_meters / 2.0)

    while y < maxy:
        sweep_line = LineString([(minx - 10.0, y), (maxx + 10.0, y)])
        clipped = rotated_poly.intersection(sweep_line)

        if not clipped.is_empty:
            restored = shapely_rotate(clipped, angle_deg, origin=utm_centroid)
            line_parts: List[LineString] = []
            if isinstance(restored, LineString):
                line_parts.append(restored)
            elif isinstance(restored, MultiLineString):
                line_parts.extend([g for g in restored.geoms if isinstance(g, LineString)])
            elif hasattr(restored, "geoms"):
                line_parts.extend([g for g in restored.geoms if isinstance(g, LineString)])

            for line in line_parts:
                if line.length > 1.0:
                    wgs84_line = shapely_transform(to_wgs84, line)
                    features.append({
                        "type": "Feature",
                        "properties": {
                            "pass_number": pass_number,
                            "spacing_meters": spacing_meters,
                            "length_meters": round(line.length, 1),
                            "layer": "AB_TRAMLINE",
                        },
                        "geometry": mapping(wgs84_line),
                    })
                    pass_number += 1

        y += spacing_meters

    return {
        "type": "FeatureCollection",
        "features": features,
    }


_WGS84_PRJ_WKT = (
    'GEOGCS["GCS_WGS_1984",DATUM["D_WGS_1984",'
    'SPHEROID["WGS_1984",6378137.0,298.257223563]],'
    'PRIMEM["Greenwich",0.0],UNIT["Degree",0.0174532925199433]]'
)


def _polygon_to_shp_parts(geom: Any) -> List[List[List[float]]]:
    """Convert a Shapely Polygon/MultiPolygon into pyshp ring lists."""
    parts: List[List[List[float]]] = []
    if geom.is_empty:
        return parts
    polys = list(geom.geoms) if hasattr(geom, "geoms") else [geom]
    for p in polys:
        if not isinstance(p, Polygon) or p.is_empty:
            continue
        parts.append([[float(x), float(y)] for x, y in p.exterior.coords])
        for interior in p.interiors:
            parts.append([[float(x), float(y)] for x, y in interior.coords])
    return parts


def export_management_zones_shapefile_zip(
    polygon_geojson: Dict[str, Any],
    field_code: str,
    management_zones: List[Dict[str, Any]],
) -> bytes:
    """
    Build an industry-standard ESRI Shapefile bundle (.shp, .shx, .dbf, .prj)
    zipped in memory for tractor cab terminals (ISOBUS / John Deere / Trimble).
    """
    coordinates = polygon_geojson.get("coordinates", [])
    shell = [(pt[0], pt[1]) for pt in coordinates[0]]
    holes = [[(pt[0], pt[1]) for pt in hole] for hole in coordinates[1:]]
    field_poly = Polygon(shell=shell, holes=holes)

    minx, miny, maxx, maxy = field_poly.bounds
    total_width = maxx - minx

    shp_buf = io.BytesIO()
    shx_buf = io.BytesIO()
    dbf_buf = io.BytesIO()

    with shapefile.Writer(shp=shp_buf, shx=shx_buf, dbf=dbf_buf, shapeType=shapefile.POLYGON) as writer:
        writer.field("FIELD_CODE", "C", size=20)
        writer.field("ZONE_ID", "N", size=4)
        writer.field("ZONE_NAME", "C", size=30)
        writer.field("NDVI_RANGE", "C", size=15)
        writer.field("HECTARES", "F", size=10, decimal=2)
        writer.field("PCT_AREA", "F", size=6, decimal=1)
        writer.field("RX_RATE", "C", size=40)

        cursor_x = minx
        active_zones = [z for z in management_zones if z.get("percentage", 0) > 0]
        if not active_zones:
            active_zones = [{
                "zone_id": 1,
                "name": "Zone 1: Optimal Vigor",
                "ndvi_range": "> 0.75",
                "hectares": 0.0,
                "percentage": 100.0,
                "prescription": "Base irrigation rate (1.0x)",
            }]

        total_pct = sum(z.get("percentage", 0) for z in active_zones) or 100.0

        for idx, zone in enumerate(active_zones):
            frac = zone.get("percentage", 0) / total_pct
            next_x = maxx if idx == len(active_zones) - 1 else cursor_x + (total_width * frac)
            strip = box(cursor_x, miny - 0.001, next_x, maxy + 0.001)
            zone_geom = field_poly.intersection(strip)
            cursor_x = next_x

            parts = _polygon_to_shp_parts(zone_geom)
            if not parts:
                continue

            writer.poly(parts)
            writer.record(
                FIELD_CODE=str(field_code)[:20],
                ZONE_ID=int(zone.get("zone_id", idx + 1)),
                ZONE_NAME=str(zone.get("name", ""))[:30],
                NDVI_RANGE=str(zone.get("ndvi_range", ""))[:15],
                HECTARES=float(zone.get("hectares", 0.0)),
                PCT_AREA=float(zone.get("percentage", 0.0)),
                RX_RATE=str(zone.get("prescription", ""))[:40],
            )

    base_name = f"{field_code}_prescription".replace(" ", "_")
    zip_buf = io.BytesIO()
    with zipfile.ZipFile(zip_buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(f"{base_name}.shp", shp_buf.getvalue())
        zf.writestr(f"{base_name}.shx", shx_buf.getvalue())
        zf.writestr(f"{base_name}.dbf", dbf_buf.getvalue())
        zf.writestr(f"{base_name}.prj", _WGS84_PRJ_WKT)

    zip_buf.seek(0)
    return zip_buf.getvalue()
