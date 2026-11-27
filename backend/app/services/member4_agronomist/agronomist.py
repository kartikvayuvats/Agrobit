import json
import logging
from typing import Dict, Any, List, Optional, Tuple

import numpy as np
import requests
from rasterio.warp import transform as warp_transform

logger = logging.getLogger(__name__)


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
        "diagnostic_source": "DETERMINISTIC",
    }

    return scouting_pins, ai_diagnostic


def generate_agronomist_diagnosis(
    *,
    gemini_api_key: str = "",
    gemini_model: str = "gemini-2.5-flash",
    gemini_timeout_seconds: float = 5.0,
    **diagnosis_inputs: Any,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Return deterministic findings, optionally with a validated Gemini interpretation.

    The deterministic result remains the fallback and authority for measured values,
    candidate anomaly pins, equipment guidance, and financial estimates. Gemini only
    rewrites the diagnosis and action text from the supplied evidence.
    """
    pins, deterministic = generate_deterministic_diagnosis(**diagnosis_inputs)
    if not gemini_api_key.strip():
        return pins, deterministic

    stats = diagnosis_inputs.get("spectral_stats", {})
    zones = diagnosis_inputs.get("management_zones", [])
    crop_type = diagnosis_inputs.get("crop_type", "crop")
    source = diagnosis_inputs.get("analysis_source", "SYNTHETIC_DEMO")
    evidence = {
        "data_source": source,
        "crop_type": crop_type,
        "measured_statistics": stats,
        "management_zones": zones,
        "deterministic_findings": {
            "root_cause": deterministic["root_cause"],
            "urgency_level": deterministic["urgency_level"],
            "action_steps": deterministic["action_steps"],
        },
        "constraints": [
            "Interpret only the supplied measured statistics and deterministic findings.",
            "Do not assert a confirmed irrigation blockage, disease, or nutrient cause.",
            "A linear pattern is only a candidate for field scouting, not proof of cause.",
            "No prior-scan trend, planting date, weather forecast, yield, or price data was supplied; do not invent them.",
            "Do not provide dollar losses or equipment commands.",
            "If data_source is SYNTHETIC_DEMO, state that the findings are illustrative synthetic demo results.",
        ],
    }
    prompt = (
        "Return one JSON object with exactly these fields: root_cause (string), "
        "urgency_level (string), action_steps (array of 1 to 4 strings). "
        "Use cautious, plain language and preserve the evidence and uncertainty. "
        "Do not add other keys. Evidence: " + json.dumps(evidence, separators=(",", ":"))
    )

    request_body = {
        "systemInstruction": {
            "parts": [{
                "text": (
                    "You are an agronomy assistant that explains verified satellite measurements. "
                    "You do not diagnose a physical root cause from spectral data alone. "
                    "Follow the user's JSON instructions exactly."
                )
            }]
        },
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.2,
            "maxOutputTokens": 512,
            "responseMimeType": "application/json",
        },
    }

    try:
        response = requests.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{gemini_model}:generateContent",
            headers={
                "Content-Type": "application/json",
                "x-goog-api-key": gemini_api_key.strip(),
            },
            json=request_body,
            timeout=gemini_timeout_seconds,
        )
        response.raise_for_status()
        response_json = response.json()
        parts = response_json["candidates"][0]["content"]["parts"]
        output_text = next(part["text"] for part in parts if isinstance(part.get("text"), str))
        interpreted = json.loads(output_text)

        root_cause = interpreted["root_cause"]
        urgency_level = interpreted["urgency_level"]
        action_steps = interpreted["action_steps"]
        if not isinstance(root_cause, str) or not isinstance(urgency_level, str):
            raise ValueError("Gemini diagnosis text fields must be strings")
        if not isinstance(action_steps, list) or not all(isinstance(step, str) for step in action_steps):
            raise ValueError("Gemini action_steps must be a list of strings")
        if not 1 <= len(action_steps) <= 4:
            raise ValueError("Gemini must return between 1 and 4 action steps")

        # Keep the source tag visible when the input pixels were synthetic.
        if source != "STAC_LIVE" and "illustrative" not in root_cause.lower():
            root_cause = f"[Illustrative Synthetic Demo] {root_cause}"

        interpreted_summary = {
            **deterministic,
            "root_cause": root_cause,
            "urgency_level": urgency_level,
            "action_steps": action_steps,
            # Never let the language model create a machine command or financial estimate.
            "equipment_override_command": deterministic["equipment_override_command"],
            "projected_loss_usd": None,
            "diagnostic_source": "GEMINI_2_5_FLASH",
        }
        return pins, interpreted_summary
    except (requests.RequestException, KeyError, IndexError, StopIteration, ValueError, TypeError, json.JSONDecodeError) as exc:
        logger.warning("Gemini interpretation unavailable; using deterministic diagnosis (%s)", type(exc).__name__)
        return pins, deterministic
