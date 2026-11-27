import numpy as np
from typing import Dict, Any, List, Optional, Tuple
from rasterio.warp import transform as warp_transform


def _is_linear_pattern(rows: np.ndarray, cols: np.ndarray) -> bool:
    """
    Check whether stressed pixel coordinates form an elongated/linear spatial pattern
    using PCA eigenvalue ratio. Returns True if major-to-minor variance ratio >= 4.0.
    """
    if len(rows) < 10:
        return False

    coords = np.vstack([rows.astype(np.float64), cols.astype(np.float64)])
    cov = np.cov(coords)
    if cov.shape != (2, 2) or not np.all(np.isfinite(cov)):
        return False

    eigvals = np.linalg.eigvalsh(cov)
    lambda_min = max(float(eigvals[0]), 1e-6)
    lambda_max = float(eigvals[1])
    return (lambda_max / lambda_min) >= 4.0


def _pixel_to_wgs84(
    row: float,
    col: float,
    array_shape: Tuple[int, int],
    polygon_coords: List[List[float]],
    raster_transform: Any = None,
    raster_crs: Any = None,
) -> List[float]:
    """
    Convert a pixel (row, col) to [longitude, latitude] in EPSG:4326.
    Uses real raster affine transform + CRS for STAC_LIVE, or bounding-box
    interpolation for SYNTHETIC_DEMO.
    """
    if raster_transform is not None and raster_crs is not None:
        x, y = raster_transform * (col + 0.5, row + 0.5)
        lngs, lats = warp_transform(raster_crs, "EPSG:4326", [x], [y])
        return [round(float(lngs[0]), 6), round(float(lats[0]), 6)]

    height, width = array_shape
    lngs = [pt[0] for pt in polygon_coords]
    lats = [pt[1] for pt in polygon_coords]
    min_lng, max_lng = min(lngs), max(lngs)
    min_lat, max_lat = min(lats), max(lats)

    frac_x = col / max(width - 1, 1)
    frac_y = row / max(height - 1, 1)

    lng = min_lng + frac_x * (max_lng - min_lng)
    lat = max_lat - frac_y * (max_lat - min_lat)
    return [round(float(lng), 6), round(float(lat), 6)]


def generate_deterministic_diagnosis(
    ndvi: np.ndarray,
    ndwi: np.ndarray,
    valid_mask: Optional[np.ndarray],
    spectral_stats: Dict[str, Any],
    management_zones: List[Dict[str, Any]],
    polygon_coords: List[List[float]],
    crop_type: str,
    analysis_source: str,
    raster_transform: Any = None,
    raster_crs: Any = None,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """
    Deterministic agronomic diagnosis (Member 4 core, no external LLM):
    - Analyzes only valid pixels using existing NDVI zone thresholds.
    - Identifies vegetation stress and checks if stressed pixels form a linear
      candidate anomaly for field scouting (without claiming proof of a drip choke).
    - Maps anomaly centroids to EPSG:4326 [lng, lat] via real raster transform/CRS
      when STAC_LIVE, and clearly labels SYNTHETIC_DEMO outputs as illustrative.
    - Leaves dollar loss fields as None until verified crop yield/price inputs exist.
    """
    is_demo = analysis_source != "STAC_LIVE"
    demo_prefix = "[Illustrative Synthetic Demo] " if is_demo else ""

    if valid_mask is not None:
        mask = valid_mask & np.isfinite(ndvi) & np.isfinite(ndwi)
    else:
        mask = np.isfinite(ndvi) & np.isfinite(ndwi)

    critical_mask = mask & (ndvi < 0.45)
    caution_mask = mask & (ndvi >= 0.45) & (ndvi < 0.60)
    stress_mask = critical_mask | caution_mask

    zone3 = next((z for z in management_zones if z["zone_id"] == 3), {})
    zone4 = next((z for z in management_zones if z["zone_id"] == 4), {})
    zone3_ha = zone3.get("hectares", 0.0)
    zone3_pct = zone3.get("percentage", 0.0)
    zone4_ha = zone4.get("hectares", 0.0)
    zone4_pct = zone4.get("percentage", 0.0)
    stressed_ha = round(zone3_ha + zone4_ha, 2)
    mean_ndvi = spectral_stats.get("mean_ndvi", 0.0)
    mean_ndwi = spectral_stats.get("mean_ndwi", 0.0)

    scouting_pins: List[Dict[str, Any]] = []

    if np.any(stress_mask):
        # Prioritize Zone 4 (< 0.45) for the primary pin; fall back to Zone 3 (0.45-0.60)
        primary_mask = critical_mask if np.any(critical_mask) else stress_mask
        rows, cols = np.where(primary_mask)
        center_row = float(np.mean(rows))
        center_col = float(np.mean(cols))

        pin_coords = _pixel_to_wgs84(
            row=center_row,
            col=center_col,
            array_shape=ndvi.shape,
            polygon_coords=polygon_coords,
            raster_transform=raster_transform if not is_demo else None,
            raster_crs=raster_crs if not is_demo else None,
        )

        linear_candidate = _is_linear_pattern(rows, cols)
        severity = "HIGH" if np.any(critical_mask) else "MEDIUM"
        local_ndwi = float(np.mean(ndwi[primary_mask]))
        local_ndvi = float(np.mean(ndvi[primary_mask]))

        if linear_candidate:
            pin_type = "LINEAR_STRESS_CANDIDATE"
            title = f"{demo_prefix}Linear Vegetation Stress Candidate"
            description = (
                f"Elongated stress cluster detected (mean NDVI {local_ndvi:.2f}, mean NDWI {local_ndwi:.2f}). "
                f"Candidate anomaly for ground scouting (e.g., possible irrigation lateral or row-level issue; not confirmed)."
            )
        else:
            pin_type = "VEGETATION_STRESS"
            title = f"{demo_prefix}Localized Vegetation Stress Zone"
            description = (
                f"Stressed canopy cluster observed (mean NDVI {local_ndvi:.2f}, mean NDWI {local_ndwi:.2f}). "
                f"Recommend ground inspection to check moisture or nutrient status."
            )

        scouting_pins.append({
            "pin_number": 1,
            "pin_type": pin_type,
            "severity": severity,
            "coordinates": pin_coords,
            "title": title,
            "description": description,
            "estimated_loss_usd": None,
            "loss_percentage": None,
        })

        # Secondary pin if both Zone 4 and Zone 3 exist as distinct areas
        if np.any(critical_mask) and np.any(caution_mask):
            c_rows, c_cols = np.where(caution_mask)
            c_coords = _pixel_to_wgs84(
                row=float(np.mean(c_rows)),
                col=float(np.mean(c_cols)),
                array_shape=ndvi.shape,
                polygon_coords=polygon_coords,
                raster_transform=raster_transform if not is_demo else None,
                raster_crs=raster_crs if not is_demo else None,
            )
            c_ndvi = float(np.mean(ndvi[caution_mask]))
            scouting_pins.append({
                "pin_number": 2,
                "pin_type": "CAUTION_ZONE",
                "severity": "MEDIUM",
                "coordinates": c_coords,
                "title": f"{demo_prefix}Moderate Canopy Caution Zone",
                "description": (
                    f"Caution-zone pixels (NDVI 0.45–0.60, local mean {c_ndvi:.2f}) covering {zone3_ha:.2f} ha."
                ),
                "estimated_loss_usd": None,
                "loss_percentage": None,
            })

        if np.any(critical_mask) and linear_candidate:
            root_cause = (
                f"{demo_prefix}Observed Zone 4 critical stress (<0.45 NDVI) across {zone4_ha:.2f} ha ({zone4_pct:.1f}%) "
                f"and Zone 3 caution stress (0.45–0.60 NDVI) across {zone3_ha:.2f} ha ({zone3_pct:.1f}%) "
                f"(mean NDVI {mean_ndvi:.3f}, mean NDWI {mean_ndwi:.3f}) "
                f"with a linear spatial pattern—candidate anomaly for field scouting."
            )
            urgency = "HIGH (Ground scouting recommended within 48 hours)"
            override_cmd = "ISOBUS: REVIEW_ZONE_4_PRESCRIPTION"
        elif np.any(critical_mask):
            root_cause = (
                f"{demo_prefix}Observed Zone 4 critical stress (<0.45 NDVI) across {zone4_ha:.2f} ha ({zone4_pct:.1f}%) "
                f"and Zone 3 caution stress (0.45–0.60 NDVI) across {zone3_ha:.2f} ha ({zone3_pct:.1f}%) "
                f"(mean NDVI {mean_ndvi:.3f}, mean NDWI {mean_ndwi:.3f})."
            )
            urgency = "HIGH (Ground scouting recommended)"
            override_cmd = "ISOBUS: REVIEW_ZONE_4_PRESCRIPTION"
        else:
            root_cause = (
                f"{demo_prefix}Observed Zone 3 caution stress (0.45–0.60 NDVI) across {zone3_ha:.2f} ha ({zone3_pct:.1f}%), "
                f"with 0.00 ha (0.0%) in Zone 4 critical stress (mean NDVI {mean_ndvi:.3f}, mean NDWI {mean_ndwi:.3f})."
            )
            urgency = "MEDIUM (Monitor and inspect caution zone)"
            override_cmd = "ISOBUS: STANDARD_RATE_HOLD"

        action_steps = [
            f"Scout Pin #1 at [{pin_coords[1]:.4f}° N, {pin_coords[0]:.4f}° E] to verify on-ground {crop_type} condition.",
            f"Inspect {stressed_ha:.2f} ha of stressed canopy (Zone 3: {zone3_ha:.2f} ha, Zone 4: {zone4_ha:.2f} ha).",
            "Check soil moisture and irrigation uniformity before applying variable-rate overrides.",
        ]
    else:
        root_cause = (
            f"{demo_prefix}No significant vegetation stress observed across valid pixels "
            f"(mean NDVI {mean_ndvi:.3f}, mean NDWI {mean_ndwi:.3f})."
        )
        urgency = "LOW (Routine monitoring)"
        override_cmd = "ISOBUS: BASE_RATE_OK"
        action_steps = [
            f"Continue routine {crop_type} monitoring; all valid pixels are above the 0.60 NDVI stress threshold.",
        ]

    ai_diagnostic = {
        "root_cause": root_cause,
        "urgency_level": urgency,
        "action_steps": action_steps,
        "equipment_override_command": override_cmd,
        "projected_loss_usd": None,
    }

    return scouting_pins, ai_diagnostic
