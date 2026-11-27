
import math
from typing import Any, Dict, List, Optional

import numpy as np

from rasterio.features import shapes

from shapely.geometry import LineString, Polygon, mapping, shape
from shapely.ops import transform, unary_union

from pyproj import CRS, Transformer


def convert_to_geojson(geometry):
    """
    Convert a Shapely geometry into GeoJSON format.
    """
    return {
        "type": "Feature",
        "geometry": mapping(geometry),
        "properties": {}
    }


def classify_ndvi_array(ndvi, valid_mask):
    """
    Convert NDVI values into management zone IDs.

    Zone 1: NDVI > 0.75
    Zone 2: 0.60 to 0.75
    Zone 3: 0.45 to below 0.60
    Zone 4: NDVI < 0.45
    """

    zone_array = np.zeros(ndvi.shape, dtype=np.uint8)

    zone_array[(ndvi > 0.75) & valid_mask] = 1

    zone_array[
        (ndvi >= 0.60) & (ndvi <= 0.75) & valid_mask
    ] = 2

    zone_array[
        (ndvi >= 0.45) & (ndvi < 0.60) & valid_mask
    ] = 3

    zone_array[(ndvi < 0.45) & valid_mask] = 4

    return zone_array


def generate_zone_geojson(
    zone_array,
    transform_affine,
    source_crs,
    valid_mask,
    zone_metadata: Optional[Dict[int, Dict[str, Any]]] = None,
):
    """
    Convert classified raster zones into WGS84 GeoJSON polygons.
    """

    features = []
    transformer = Transformer.from_crs(
        source_crs,
        "EPSG:4326",
        always_xy=True
    )

    for zone_id in range(1, 5):

        zone_mask = (zone_array == zone_id) & valid_mask

        if not np.any(zone_mask):
            continue

        polygons = []

        for geometry, value in shapes(
            zone_array.astype(np.uint8),
            mask=zone_mask,
            transform=transform_affine
        ):
            if value == zone_id:
                polygons.append(shape(geometry))

        if not polygons:
            continue

        merged_polygon = unary_union(polygons)

        geo_geometry = transform(
            transformer.transform,
            merged_polygon
        )

        properties: Dict[str, Any] = {
            "zone_id": zone_id
        }
        if zone_metadata and zone_id in zone_metadata:
            meta = zone_metadata[zone_id]
            properties.update({
                "name": meta.get("name"),
                "ndvi_range": meta.get("ndvi_range"),
                "hectares": meta.get("hectares"),
                "percentage": meta.get("percentage"),
                "prescription": meta.get("prescription"),
                "pixel_count": meta.get("pixel_count", 0),
            })

        features.append({
            "type": "Feature",
            "geometry": mapping(geo_geometry),
            "properties": properties,
        })

    return {
        "type": "FeatureCollection",
        "features": features
    }


def generate_scouting_pins_from_zones(
    ndvi: np.ndarray,
    ndwi: np.ndarray,
    valid_mask: np.ndarray,
    zone_array: np.ndarray,
    zones_geojson: Optional[Dict[str, Any]],
    zones_summary: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """
    Derive field-inspection scouting markers from actual Zone 3 (Caution) and
    Zone 4 (Critical Deficit) satellite polygons without fabricating losses
    or assuming water shortage.
    """
    if not zones_geojson or not zones_geojson.get("features"):
        return []

    summary_by_id = {int(z["zone_id"]): z for z in zones_summary}
    pins: List[Dict[str, Any]] = []
    pin_num = 1

    # Prioritize Zone 4 (Critical Deficit) then Zone 3 (Caution)
    for zone_id, pin_type, severity in (
        (4, "CRITICAL_INVESTIGATION", "HIGH"),
        (3, "FIELD_INSPECTION", "MEDIUM"),
    ):
        zone_mask = (zone_array == zone_id) & valid_mask
        if not np.any(zone_mask):
            continue

        matching_features = [
            feat for feat in zones_geojson["features"]
            if int(feat.get("properties", {}).get("zone_id", 0)) == zone_id
        ]
        if not matching_features:
            continue

        geom = shape(matching_features[0]["geometry"])
        if geom.is_empty:
            continue

        # Select the largest contiguous patch so the marker lands on the primary zone body
        target_patch = (
            max(geom.geoms, key=lambda g: g.area)
            if hasattr(geom, "geoms")
            else geom
        )
        rep_pt = target_patch.representative_point()

        zone_ndvi = float(np.nanmean(ndvi[zone_mask]))
        zone_ndwi = float(np.nanmean(ndwi[zone_mask]))
        zone_info = summary_by_id.get(zone_id, {})
        ha = zone_info.get("hectares", 0.0)
        pct = zone_info.get("percentage", 0.0)

        label = "Critical Deficit Investigation" if zone_id == 4 else "Caution Field Inspection"
        pins.append({
            "pin_number": pin_num,
            "pin_type": pin_type,
            "severity": severity,
            "coordinates": [round(float(rep_pt.x), 6), round(float(rep_pt.y), 6)],
            "title": f"Zone {zone_id} {label} ({ha} ha)",
            "description": (
                f"Covers {ha} ha ({pct}% of field). Measured mean NDVI={zone_ndvi:.3f}, "
                f"mean NDWI={zone_ndwi:.3f}. Ground inspection needed to verify cause "
                "(crop stage, bare soil, pests/nutrients, or irrigation equipment) before action."
            ),
            "estimated_loss_usd": 0.0,
            "loss_percentage": 0.0,
        })
        pin_num += 1

    return pins


def get_utm_epsg_from_lon_lat(lon: float, lat: float) -> str:
    """
    Determine the appropriate UTM metric CRS (EPSG code) for a WGS84 point.
    """
    if not (math.isfinite(lon) and math.isfinite(lat)):
        raise ValueError("Centroid coordinates must be finite numbers.")
    if not (-180.0 <= lon <= 180.0 and -90.0 <= lat <= 90.0):
        raise ValueError("Centroid coordinates are outside valid WGS84 bounds.")

    zone = int((lon + 180.0) // 6.0) + 1
    zone = max(1, min(60, zone))
    epsg_code = (32600 + zone) if lat >= 0.0 else (32700 + zone)
    return f"EPSG:{epsg_code}"


def _compute_optimal_heading_deg(polygon_metric: Polygon) -> float:
    """
    Compute the compass heading (0-180 deg clockwise from North) of the
    longest edge of the polygon's minimum rotated rectangle.
    """
    rect = polygon_metric.minimum_rotated_rectangle
    coords = list(rect.exterior.coords)
    if len(coords) < 4:
        return 0.0

    best_len = -1.0
    best_dx = 0.0
    best_dy = 1.0

    for i in range(len(coords) - 1):
        dx = coords[i + 1][0] - coords[i][0]
        dy = coords[i + 1][1] - coords[i][1]
        edge_len = math.hypot(dx, dy)
        if edge_len > best_len:
            best_len = edge_len
            best_dx = dx
            best_dy = dy

    if best_len <= 0.0:
        return 0.0

    return math.degrees(math.atan2(best_dx, best_dy)) % 180.0


def _extract_linestrings(geometry: Any) -> List[LineString]:
    """
    Extract non-degenerate LineString segments from any Shapely intersection result.
    """
    if geometry is None or geometry.is_empty:
        return []

    if isinstance(geometry, LineString):
        return [geometry] if geometry.length > 1e-3 else []

    if hasattr(geometry, "geoms"):
        segments: List[LineString] = []
        for sub_geom in geometry.geoms:
            segments.extend(_extract_linestrings(sub_geom))
        return segments

    return []


def generate_ab_tramlines(
    polygon_geojson: Dict[str, Any],
    spacing_meters: float = 12.0,
    heading_deg: Optional[float] = None,
    metric_crs: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Generate parallel AB tractor guidance tramlines inside a WGS84 field polygon.

    All geometric spacing and clipping calculations are performed in a projected
    metric CRS (auto-selected UTM zone by default) and reprojected to EPSG:4326
    for GeoJSON output.

    Args:
        polygon_geojson: GeoJSON Polygon (or Feature containing a Polygon) in EPSG:4326.
        spacing_meters: Perpendicular distance in metres between adjacent passes (default 12.0).
        heading_deg: Optional compass bearing in degrees clockwise from North
            (0 = North-South, 90 = East-West). If omitted, aligns with the field's
            longest minimum-rotated-rectangle edge.
        metric_crs: Optional projected metric CRS (e.g. 'EPSG:32643'). Auto-detected if omitted.

    Returns:
        GeoJSON FeatureCollection of LineString features with line IDs and spacing metadata.
    """
    if not math.isfinite(spacing_meters) or spacing_meters <= 0.0:
        raise ValueError("spacing_meters must be a positive finite number.")

    if heading_deg is not None and not math.isfinite(heading_deg):
        raise ValueError("heading_deg must be a finite number.")

    if not isinstance(polygon_geojson, dict):
        raise ValueError("polygon_geojson must be a dictionary.")

    geom_dict = (
        polygon_geojson.get("geometry")
        if polygon_geojson.get("type") == "Feature"
        else polygon_geojson
    )

    if not isinstance(geom_dict, dict) or geom_dict.get("type") != "Polygon":
        raise ValueError("Input geometry must be a GeoJSON Polygon.")

    polygon_wgs84 = shape(geom_dict)
    if not isinstance(polygon_wgs84, Polygon) or not polygon_wgs84.is_valid or polygon_wgs84.is_empty:
        raise ValueError("Invalid or empty field polygon supplied for tramline generation.")

    if polygon_wgs84.area <= 0.0:
        raise ValueError("Field polygon must have positive area.")

    if metric_crs is None:
        centroid = polygon_wgs84.centroid
        target_crs = get_utm_epsg_from_lon_lat(centroid.x, centroid.y)
    else:
        crs_obj = CRS.from_user_input(metric_crs)
        if not crs_obj.is_projected:
            raise ValueError(f"metric_crs must be a projected metric CRS, got: {metric_crs}")
        target_crs = metric_crs

    to_metric = Transformer.from_crs("EPSG:4326", target_crs, always_xy=True)
    to_wgs84 = Transformer.from_crs(target_crs, "EPSG:4326", always_xy=True)

    polygon_metric = transform(to_metric.transform, polygon_wgs84)
    if not polygon_metric.is_valid or polygon_metric.is_empty or polygon_metric.area <= 0.0:
        raise ValueError("Projected field polygon is invalid or empty.")

    effective_heading = (
        float(heading_deg) % 180.0
        if heading_deg is not None
        else _compute_optimal_heading_deg(polygon_metric)
    )

    theta = math.radians(effective_heading)
    # Unit vector along the AB pass and unit perpendicular vector (cross-track)
    along_u = (math.sin(theta), math.cos(theta))
    perp_n = (math.cos(theta), -math.sin(theta))

    exterior_coords = list(polygon_metric.exterior.coords)
    u_vals = [x * along_u[0] + y * along_u[1] for x, y in exterior_coords]
    n_vals = [x * perp_n[0] + y * perp_n[1] for x, y in exterior_coords]

    u_min, u_max = min(u_vals), max(u_vals)
    n_min, n_max = min(n_vals), max(n_vals)
    n_span = n_max - n_min

    # Pad along-track endpoints beyond the polygon extents before clipping
    pad = max(spacing_meters, 50.0)
    u_start = u_min - pad
    u_end = u_max + pad

    offsets: List[float] = []
    if n_span <= spacing_meters:
        offsets.append(0.5 * (n_min + n_max))
    else:
        current_n = n_min + 0.5 * spacing_meters
        while current_n < n_max - 1e-6:
            offsets.append(current_n)
            current_n += spacing_meters

    features: List[Dict[str, Any]] = []
    pass_number = 0
    total_length_meters = 0.0

    for offset_n in offsets:
        p1 = (
            offset_n * perp_n[0] + u_start * along_u[0],
            offset_n * perp_n[1] + u_start * along_u[1],
        )
        p2 = (
            offset_n * perp_n[0] + u_end * along_u[0],
            offset_n * perp_n[1] + u_end * along_u[1],
        )

        pass_line = LineString([p1, p2])
        clipped = pass_line.intersection(polygon_metric)
        segments = _extract_linestrings(clipped)

        if not segments:
            continue

        # Sort segments along the pass direction for deterministic ordering
        segments.sort(
            key=lambda seg: (
                seg.centroid.x * along_u[0] + seg.centroid.y * along_u[1]
            )
        )

        pass_number += 1
        for seg_idx, seg_metric in enumerate(segments, start=1):
            seg_wgs84 = transform(to_wgs84.transform, seg_metric)
            coords = [[round(float(x), 7), round(float(y), 7)] for x, y in seg_wgs84.coords]
            if len(coords) < 2 or coords[0] == coords[-1]:
                continue

            seg_length = round(float(seg_metric.length), 2)
            total_length_meters += seg_length

            line_id = (
                f"AB-{pass_number:03d}"
                if len(segments) == 1
                else f"AB-{pass_number:03d}-{seg_idx}"
            )

            features.append({
                "type": "Feature",
                "geometry": {
                    "type": "LineString",
                    "coordinates": coords,
                },
                "properties": {
                    "line_id": line_id,
                    "pass_number": pass_number,
                    "segment_number": seg_idx,
                    "spacing_meters": float(spacing_meters),
                    "heading_deg": round(effective_heading, 2),
                    "length_meters": seg_length,
                    "metric_crs": target_crs,
                },
            })

    return {
        "type": "FeatureCollection",
        "metadata": {
            "spacing_meters": float(spacing_meters),
            "heading_deg": round(effective_heading, 2),
            "metric_crs": target_crs,
            "total_passes": pass_number,
            "total_lines": len(features),
            "total_length_meters": round(total_length_meters, 2),
        },
        "features": features,
    }
