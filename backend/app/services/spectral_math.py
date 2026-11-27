
import numpy as np
from typing import Dict, Any, List, Tuple, Optional
from shapely.geometry import Polygon
from shapely.geometry.polygon import orient
from pyproj import Geod


def calculate_ndvi(band_nir: np.ndarray, band_red: np.ndarray) -> np.ndarray:
    """
    Calculate NDVI:
    (NIR - Red) / (NIR + Red)

    Invalid pixels and zero denominators are returned as NaN.
    """
    nir = np.asarray(band_nir, dtype=np.float32)
    red = np.asarray(band_red, dtype=np.float32)

    denominator = nir + red
    valid = (
        np.isfinite(nir)
        & np.isfinite(red)
        & (denominator > 1e-6)
    )

    ndvi = np.full(nir.shape, np.nan, dtype=np.float32)

    np.divide(
        nir - red,
        denominator,
        out=ndvi,
        where=valid
    )

    return np.clip(ndvi, -1.0, 1.0)


def calculate_ndwi(band_nir: np.ndarray, band_swir: np.ndarray) -> np.ndarray:
    """
    Calculate vegetation-water index:
    (NIR - SWIR) / (NIR + SWIR)

    Invalid pixels and zero denominators are returned as NaN.
    """
    nir = np.asarray(band_nir, dtype=np.float32)
    swir = np.asarray(band_swir, dtype=np.float32)

    denominator = nir + swir
    valid = (
        np.isfinite(nir)
        & np.isfinite(swir)
        & (denominator > 1e-6)
    )

    ndwi = np.full(nir.shape, np.nan, dtype=np.float32)

    np.divide(
        nir - swir,
        denominator,
        out=ndwi,
        where=valid
    )

    return np.clip(ndwi, -1.0, 1.0)


def _combined_valid_mask(
    ndvi: np.ndarray,
    ndwi: np.ndarray,
    valid_mask: Optional[np.ndarray] = None
) -> np.ndarray:
    """Create a mask containing only finite, valid NDVI and NDWI pixels."""
    mask = np.isfinite(ndvi) & np.isfinite(ndwi)

    if valid_mask is not None:
        mask &= np.asarray(valid_mask, dtype=bool)

    return mask


def compute_spectral_stats(
    ndvi: np.ndarray,
    ndwi: np.ndarray,
    total_area_hectares: float,
    perimeter_meters: float,
    valid_mask: Optional[np.ndarray] = None
) -> Dict[str, Any]:
    """Calculate spectral statistics across valid field pixels."""

    mask = _combined_valid_mask(ndvi, ndwi, valid_mask)

    valid_ndvi = ndvi[mask]
    valid_ndwi = ndwi[mask]

    if valid_ndvi.size == 0:
        return {
            "mean_ndvi": 0.0,
            "min_ndvi": 0.0,
            "max_ndvi": 0.0,
            "mean_ndwi": 0.0,
            "stress_zone_pct": 0.0,
            "area_hectares": round(total_area_hectares, 2),
            "perimeter_meters": round(perimeter_meters, 1),
            "total_valid_pixels": 0,
            "healthy_area_hectares": 0.0,
            "inspection_area_hectares": 0.0,
            "critical_area_hectares": 0.0,
        }

    total_pixels = int(valid_ndvi.size)
    healthy_count = int(np.sum(valid_ndvi >= 0.60))
    inspection_count = int(np.sum((valid_ndvi >= 0.45) & (valid_ndvi < 0.60)))
    critical_count = int(np.sum(valid_ndvi < 0.45))

    stressed_count = inspection_count + critical_count
    stress_pct = (stressed_count / total_pixels) * 100.0

    return {
        "mean_ndvi": round(float(np.mean(valid_ndvi)), 3),
        "min_ndvi": round(float(np.min(valid_ndvi)), 3),
        "max_ndvi": round(float(np.max(valid_ndvi)), 3),
        "mean_ndwi": round(float(np.mean(valid_ndwi)), 3),
        "stress_zone_pct": round(float(stress_pct), 1),
        "area_hectares": round(total_area_hectares, 2),
        "perimeter_meters": round(perimeter_meters, 1),
        "total_valid_pixels": total_pixels,
        "healthy_area_hectares": round((healthy_count / total_pixels) * total_area_hectares, 2),
        "inspection_area_hectares": round((inspection_count / total_pixels) * total_area_hectares, 2),
        "critical_area_hectares": round((critical_count / total_pixels) * total_area_hectares, 2),
    }


def compute_management_zones(
    ndvi: np.ndarray,
    total_area_hectares: float,
    valid_mask: Optional[np.ndarray] = None
) -> List[Dict[str, Any]]:
    """
    Classify valid NDVI pixels into four management zones.

    Zone 1: NDVI > 0.75
    Zone 2: 0.60 <= NDVI <= 0.75
    Zone 3: 0.45 <= NDVI < 0.60
    Zone 4: NDVI < 0.45
    """

    mask = np.isfinite(ndvi)

    if valid_mask is not None:
        mask &= np.asarray(valid_mask, dtype=bool)

    pixels = ndvi[mask]
    total_pixels = pixels.size

    definitions = [
        {
            "id": 1,
            "name": "Zone 1: Optimal Vigor",
            "range": "> 0.75",
            "rx": "Optimal vigor – base irrigation rate"
        },
        {
            "id": 2,
            "name": "Zone 2: Moderate Vigor",
            "range": "0.60 - 0.75",
            "rx": "Moderate vigor – normal rate"
        },
        {
            "id": 3,
            "name": "Zone 3: Caution",
            "range": "0.45 - < 0.60",
            "rx": "Caution – field inspection"
        },
        {
            "id": 4,
            "name": "Zone 4: Critical Deficit",
            "range": "< 0.45",
            "rx": "Critical deficit – flag for investigation and evaluate irrigation needs"
        },
    ]

    if total_pixels == 0:
        return [
            {
                "zone_id": d["id"],
                "name": d["name"],
                "ndvi_range": d["range"],
                "hectares": 0.0,
                "percentage": 0.0,
                "prescription": d["rx"],
                "pixel_count": 0,
            }
            for d in definitions
        ]

    counts = [
        int(np.sum(pixels > 0.75)),
        int(np.sum((pixels >= 0.60) & (pixels <= 0.75))),
        int(np.sum((pixels >= 0.45) & (pixels < 0.60))),
        int(np.sum(pixels < 0.45)),
    ]

    zones = []

    for definition, count in zip(definitions, counts):
        percentage = (count / total_pixels) * 100.0
        hectares = (count / total_pixels) * total_area_hectares

        zones.append({
            "zone_id": definition["id"],
            "name": definition["name"],
            "ndvi_range": definition["range"],
            "hectares": round(hectares, 2),
            "percentage": round(percentage, 1),
            "prescription": definition["rx"],
            "pixel_count": count,
        })

    return zones


_WGS84_GEOD = Geod(ellps="WGS84")


def calculate_polygon_metrics(
    coordinates: List[List[float]],
    holes: Optional[List[List[List[float]]]] = None,
) -> Tuple[float, float]:
    """
    Calculate geodesic area and perimeter for a WGS84 polygon.

    Coordinates must use [longitude, latitude].
    """
    if len(coordinates) < 3:
        return 0.0, 0.0

    polygon = Polygon(
        shell=coordinates,
        holes=holes or []
    )

    if not polygon.is_valid or polygon.is_empty:
        raise ValueError("Invalid polygon supplied for area calculation.")

    polygon = orient(polygon, sign=1.0)

    area_sq_meters, perimeter_meters = (
        _WGS84_GEOD.geometry_area_perimeter(polygon)
    )

    area_hectares = abs(area_sq_meters) / 10000.0

    return (
        round(area_hectares, 2),
        round(abs(perimeter_meters), 1)
    )


def generate_mp_synthetic_arrays(
    height: int = 120,
    width: int = 150
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Generate illustrative synthetic arrays for a Madhya Pradesh demo.

    These are NOT real satellite observations.
    Returns: (band_red, band_nir, band_swir)
    """
    rng = np.random.default_rng(42)

    red = rng.uniform(
        0.04, 0.08, size=(height, width)
    ).astype(np.float32)

    nir = rng.uniform(
        0.40, 0.55, size=(height, width)
    ).astype(np.float32)

    swir = rng.uniform(
        0.12, 0.18, size=(height, width)
    ).astype(np.float32)

    # Natural vegetation-vigor gradient.
    x_grad = np.linspace(0.0, 0.15, width, dtype=np.float32)
    nir += x_grad

    # Illustrative synthetic stress anomaly.
    choke_start_x = int(width * 0.70)
    choke_end_x = int(width * 0.85)
    choke_y_start = int(height * 0.20)
    choke_y_end = int(height * 0.85)

    nir[
        choke_y_start:choke_y_end,
        choke_start_x:choke_end_x
    ] *= 0.45

    red[
        choke_y_start:choke_y_end,
        choke_start_x:choke_end_x
    ] *= 1.80

    swir[
        choke_y_start:choke_y_end,
        choke_start_x:choke_end_x
    ] *= 2.10

    return red, nir, swir
