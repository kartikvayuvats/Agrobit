import numpy as np
from typing import Dict, Any, List, Tuple, Optional
from shapely.geometry import Polygon
from shapely.geometry.polygon import orient
from pyproj import Geod


def calculate_ndvi(band_nir: np.ndarray, band_red: np.ndarray) -> np.ndarray:
    """
    Compute Normalized Difference Vegetation Index (NDVI).
    Formula: (NIR - Red) / (NIR + Red)
    NIR: Sentinel-2 Band 8 (842 nm)
    Red: Sentinel-2 Band 4 (665 nm)
    """
    nir = band_nir.astype(np.float32)
    red = band_red.astype(np.float32)
    denominator = nir + red
    
    # Avoid zero division and invalid floating point values
    with np.errstate(divide="ignore", invalid="ignore"):
        ndvi = np.where(denominator != 0, (nir - red) / denominator, 0.0)
    
    # Clip to standard spectral reflectance range [-1.0, 1.0]
    return np.clip(ndvi, -1.0, 1.0)


def calculate_ndwi(band_nir: np.ndarray, band_swir: np.ndarray) -> np.ndarray:
    """
    Compute Normalized Difference Water Index (NDWI) for leaf canopy water content.
    Formula: (NIR - SWIR) / (NIR + SWIR)
    NIR:  Sentinel-2 Band 8 (842 nm)
    SWIR: Sentinel-2 Band 11 (1610 nm)
    """
    nir = band_nir.astype(np.float32)
    swir = band_swir.astype(np.float32)
    denominator = nir + swir

    with np.errstate(divide="ignore", invalid="ignore"):
        ndwi = np.where(denominator != 0, (nir - swir) / denominator, 0.0)

    return np.clip(ndwi, -1.0, 1.0)


def compute_spectral_stats(
    ndvi: np.ndarray,
    ndwi: np.ndarray,
    total_area_hectares: float,
    perimeter_meters: float,
    valid_mask: np.ndarray = None
) -> Dict[str, Any]:
    """Calculate mean, min, max, and stress percentages across valid field pixels."""
    if valid_mask is not None:
        valid_ndvi = ndvi[valid_mask]
        valid_ndwi = ndwi[valid_mask]
    else:
        valid_ndvi = ndvi[~np.isnan(ndvi)]
        valid_ndwi = ndwi[~np.isnan(ndwi)]

    if len(valid_ndvi) == 0:
        return {
            "mean_ndvi": 0.0,
            "min_ndvi": 0.0,
            "max_ndvi": 0.0,
            "mean_ndwi": 0.0,
            "stress_zone_pct": 0.0,
            "area_hectares": round(total_area_hectares, 2),
            "perimeter_meters": round(perimeter_meters, 1),
        }

    # Stress zone threshold: NDVI < 0.60
    stressed_count = np.sum(valid_ndvi < 0.60)
    stress_pct = (stressed_count / len(valid_ndvi)) * 100.0

    return {
        "mean_ndvi": round(float(np.mean(valid_ndvi)), 3),
        "min_ndvi": round(float(np.min(valid_ndvi)), 3),
        "max_ndvi": round(float(np.max(valid_ndvi)), 3),
        "mean_ndwi": round(float(np.mean(valid_ndwi)), 3),
        "stress_zone_pct": round(float(stress_pct), 1),
        "area_hectares": round(total_area_hectares, 2),
        "perimeter_meters": round(perimeter_meters, 1),
    }


def compute_management_zones(
    ndvi: np.ndarray,
    total_area_hectares: float,
    valid_mask: np.ndarray = None
) -> List[Dict[str, Any]]:
    """
    Categorize continuous NDVI matrix into 4 discrete agronomic zones:
    Zone 1: Optimal Vigor (> 0.75) -> Base irrigation rate
    Zone 2: Moderate Vigor (0.60 - 0.75) -> Normal rate
    Zone 3: Caution (0.45 - 0.60) -> Inspection flagged
    Zone 4: Critical Deficit (< 0.45) -> Variable rate +25% water prescription
    """
    if valid_mask is not None:
        pixels = ndvi[valid_mask]
    else:
        pixels = ndvi[~np.isnan(ndvi)]

    total_pixels = len(pixels)
    if total_pixels == 0:
        total_pixels = 1

    z1_count = int(np.sum(pixels > 0.75))
    z2_count = int(np.sum((pixels >= 0.60) & (pixels <= 0.75)))
    z3_count = int(np.sum((pixels >= 0.45) & (pixels < 0.60)))
    z4_count = int(np.sum(pixels < 0.45))

    counts = [z1_count, z2_count, z3_count, z4_count]
    definitions = [
        {"id": 1, "name": "Zone 1: Optimal Vigor", "range": "> 0.75", "rx": "Base irrigation rate (1.0x)"},
        {"id": 2, "name": "Zone 2: Moderate Vigor", "range": "0.60 - 0.75", "rx": "Standard fertigation rate"},
        {"id": 3, "name": "Zone 3: Caution", "range": "0.45 - 0.60", "rx": "Ground scout flag / Check nozzle"},
        {"id": 4, "name": "Zone 4: Critical Deficit", "range": "< 0.45", "rx": "Variable Rate +25% water boost"},
    ]

    zones = []
    for d, count in zip(definitions, counts):
        pct = (count / total_pixels) * 100.0
        hectares = (count / total_pixels) * total_area_hectares
        zones.append({
            "zone_id": d["id"],
            "name": d["name"],
            "ndvi_range": d["range"],
            "hectares": round(hectares, 2),
            "percentage": round(pct, 1),
            "prescription": d["rx"],
        })

    return zones


_WGS84_GEOD = Geod(ellps="WGS84")


def calculate_polygon_metrics(
    coordinates: List[List[float]],
    holes: Optional[List[List[List[float]]]] = None,
) -> Tuple[float, float]:
    """
    Compute geodesic area in hectares and perimeter in meters for a WGS84 (EPSG:4326) polygon.
    coordinates: Exterior ring as List of [lng, lat]
    holes: Optional list of interior rings (each a List of [lng, lat]) to exclude from area
    """
    if len(coordinates) < 3:
        return 0.0, 0.0

    poly = orient(Polygon(shell=coordinates, holes=holes or []), sign=1.0)
    area_sq_meters, perimeter_meters = _WGS84_GEOD.geometry_area_perimeter(poly)
    area_hectares = abs(area_sq_meters) / 10000.0

    return round(area_hectares, 2), round(abs(perimeter_meters), 1)


def generate_mp_synthetic_arrays(height: int = 120, width: int = 150) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Generates illustrative synthetic multispectral arrays for Madhya Pradesh demo fallback.
    Not a real farm or real satellite observation.
    Returns: (band_red, band_nir, band_swir)
    """
    np.random.seed(42)
    # Base healthy reflectance
    red = np.random.uniform(0.04, 0.08, size=(height, width)).astype(np.float32)
    nir = np.random.uniform(0.40, 0.55, size=(height, width)).astype(np.float32)
    swir = np.random.uniform(0.12, 0.18, size=(height, width)).astype(np.float32)

    # Inject natural vigor gradient (west to east)
    x_grad = np.linspace(0.0, 0.15, width)
    nir += x_grad

    # Inject the Eastern Drip Choke Anomaly (linear stress deficit)
    choke_start_x = int(width * 0.70)
    choke_end_x = int(width * 0.85)
    choke_y_start = int(height * 0.20)
    choke_y_end = int(height * 0.85)

    # Drop NIR (reflecting damaged mesophyll cells)
    nir[choke_y_start:choke_y_end, choke_start_x:choke_end_x] *= 0.45
    # Increase Red absorption deficit
    red[choke_y_start:choke_y_end, choke_start_x:choke_end_x] *= 1.80
    # Increase SWIR (water loss / desiccation)
    swir[choke_y_start:choke_y_end, choke_start_x:choke_end_x] *= 2.10

    return red, nir, swir
