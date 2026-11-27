import io
import base64
import numpy as np
import matplotlib
matplotlib.use("Agg")  # Headless backend for web servers
import matplotlib.pyplot as plt
import rasterio
from rasterio.mask import mask as rasterio_mask
from rasterio.warp import transform_geom, reproject, Resampling, transform as warp_transform
from typing import List, Dict, Any, Optional, Tuple


def _clip_reference_band(
    url: str,
    polygon_geojson: Dict[str, Any]
) -> Tuple[np.ndarray, np.ndarray, Any, Any]:
    """
    Open the reference band (Red / B04), reproject the EPSG:4326 polygon to the
    raster's CRS, and clip it to the field boundary while preserving nodata.
    Returns: (band_data, valid_mask, clipped_transform, raster_crs)
    """
    with rasterio.open(url) as src:
        if src.crs is None:
            raise ValueError(f"Reference raster has no CRS: {url}")

        reprojected_geom = transform_geom("EPSG:4326", src.crs, polygon_geojson)

        clipped, out_transform = rasterio_mask(
            src,
            [reprojected_geom],
            crop=True,
            all_touched=True,
            filled=False,
        )

        data = clipped.data[0].astype(np.float32)
        valid_mask = ~clipped.mask[0]

        if src.nodata is not None:
            if isinstance(src.nodata, float) and np.isnan(src.nodata):
                valid_mask &= ~np.isnan(data)
            else:
                valid_mask &= (data != src.nodata)

        valid_mask &= np.isfinite(data)
        data[~valid_mask] = np.nan

        if not np.any(valid_mask):
            raise ValueError("Clipped reference band has no valid pixels inside the polygon.")

        return data, valid_mask, out_transform, src.crs


# Official Sentinel-2 L2A Scene Classification Layer (SCL) classes to exclude:
# 0: No Data, 1: Saturated/Defective, 3: Cloud Shadows, 7: Unclassified,
# 8: Cloud Medium Probability, 9: Cloud High Probability, 10: Thin Cirrus,
# 11: Snow or Ice.
# Note: Class 2 (Dark Features / Cast Shadows) is retained because dark moist
# soil or dense canopy in flat fields can be misclassified as class 2.
_SCL_EXCLUDED_CLASSES = (0, 1, 3, 7, 8, 9, 10, 11)


def _align_band_to_reference(
    url: str,
    dst_shape: Tuple[int, int],
    dst_transform: Any,
    dst_crs: Any,
    resampling: Resampling = Resampling.bilinear,
) -> Tuple[np.ndarray, np.ndarray]:
    """
    Open a secondary band (NIR, SWIR, or SCL) and reproject/resample it
    onto the exact grid shape, transform, and CRS of the clipped reference band.
    """
    with rasterio.open(url) as src:
        if src.crs is None:
            raise ValueError(f"Secondary raster has no CRS: {url}")

        dst_array = np.full(dst_shape, np.nan, dtype=np.float32)

        reproject(
            source=rasterio.band(src, 1),
            destination=dst_array,
            src_transform=src.transform,
            src_crs=src.crs,
            src_nodata=src.nodata,
            dst_transform=dst_transform,
            dst_crs=dst_crs,
            dst_nodata=np.nan,
            resampling=resampling,
        )

        valid_mask = np.isfinite(dst_array)
        return dst_array, valid_mask


def fetch_and_clip_sentinel2_bands(
    assets: Dict[str, Optional[str]],
    polygon_geojson: Dict[str, Any]
) -> Dict[str, Any]:
    """
    Read Red (B04), NIR (B08), SWIR (B11), and SCL STAC asset URLs via Rasterio,
    reproject the field polygon from EPSG:4326, align all bands to a common
    10m grid, and mask pixels outside the field, with nodata, or with clouds/shadows.
    """
    required_keys = ("red", "nir", "swir", "scl")
    missing = [k for k in required_keys if not assets.get(k)]
    if missing:
        raise ValueError(f"Missing required STAC asset URL(s): {', '.join(missing)}")

    with rasterio.Env(
        GDAL_HTTP_TIMEOUT="10",
        GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR",
    ):
        red_data, red_valid, ref_transform, ref_crs = _clip_reference_band(
            assets["red"], polygon_geojson
        )

        nir_data, nir_valid = _align_band_to_reference(
            assets["nir"], red_data.shape, ref_transform, ref_crs, resampling=Resampling.bilinear
        )
        swir_data, swir_valid = _align_band_to_reference(
            assets["swir"], red_data.shape, ref_transform, ref_crs, resampling=Resampling.bilinear
        )
        scl_data, scl_valid = _align_band_to_reference(
            assets["scl"], red_data.shape, ref_transform, ref_crs, resampling=Resampling.nearest
        )

    scl_classes = np.where(scl_valid, scl_data, 0).astype(np.int32)
    scl_clear = scl_valid & ~np.isin(scl_classes, _SCL_EXCLUDED_CLASSES)

    valid_mask = red_valid & nir_valid & swir_valid & scl_clear
    if not np.any(valid_mask):
        raise ValueError("No clear, unmasked pixels remain after cloud/shadow and boundary masking.")

    red_data[~valid_mask] = np.nan
    nir_data[~valid_mask] = np.nan
    swir_data[~valid_mask] = np.nan

    return {
        "red": red_data,
        "nir": nir_data,
        "swir": swir_data,
        "valid_mask": valid_mask,
        "transform": ref_transform,
        "crs": ref_crs,
        "shape": red_data.shape,
    }


def generate_ndvi_colored_png_base64(
    ndvi_array: np.ndarray,
    colormap_name: str = "RdYlGn",
    valid_mask: Optional[np.ndarray] = None
) -> str:
    """
    Renders 2D NDVI array into a transparent RGBA PNG encoded as a base64 Data URI.
    Uses the standard scientific RdYlGn (Red-Yellow-Green) agricultural colormap.
    """
    # Normalize NDVI from [0.20, 0.85] to [0, 1] for visual contrast in farm canopy
    vmin, vmax = 0.20, 0.85
    safe_ndvi = np.where(np.isfinite(ndvi_array), ndvi_array, vmin)
    norm_ndvi = np.clip((safe_ndvi - vmin) / (vmax - vmin), 0.0, 1.0)

    # Get colormap
    cmap = plt.get_cmap(colormap_name)
    rgba = cmap(norm_ndvi)

    # Set semi-transparency for valid field pixels, full transparency outside
    if valid_mask is not None:
        alpha_mask = valid_mask & np.isfinite(ndvi_array)
        rgba[..., 3] = np.where(alpha_mask, 0.82, 0.0)
    else:
        rgba[..., 3] = np.where(np.isfinite(ndvi_array), 0.82, 0.0)

    # Encode directly to PNG buffer
    buf = io.BytesIO()
    plt.imsave(buf, rgba, format="png")
    buf.seek(0)
    img_b64 = base64.b64encode(buf.read()).decode("utf-8")
    buf.close()

    return f"data:image/png;base64,{img_b64}"


def calculate_raster_mapbox_bounds(
    raster_transform: Any,
    shape: Tuple[int, int],
    src_crs: Any,
) -> List[List[float]]:
    """
    Computes exact Mapbox ImageSource 4-corner coordinates from the clipped
    raster's affine transform, dimensions (height, width), and CRS.
    Returns: [[top-left], [top-right], [bottom-right], [bottom-left]] in EPSG:4326 [lng, lat].
    """
    height, width = shape
    tl_x, tl_y = raster_transform * (0, 0)
    tr_x, tr_y = raster_transform * (width, 0)
    br_x, br_y = raster_transform * (width, height)
    bl_x, bl_y = raster_transform * (0, height)

    xs = [tl_x, tr_x, br_x, bl_x]
    ys = [tl_y, tr_y, br_y, bl_y]

    lngs, lats = warp_transform(src_crs, "EPSG:4326", xs, ys)
    return [[float(lngs[i]), float(lats[i])] for i in range(4)]


def calculate_mapbox_image_bounds(coordinates: List[List[float]]) -> List[List[float]]:
    """
    Computes Mapbox ImageSource 4-corner coordinates:
    Coordinates must be in order:
    [ [top-left], [top-right], [bottom-right], [bottom-left] ]
    where each point is [longitude, latitude].
    """
    lngs = [pt[0] for pt in coordinates]
    lats = [pt[1] for pt in coordinates]

    min_lng, max_lng = min(lngs), max(lngs)
    min_lat, max_lat = min(lats), max(lats)

    # Small padding for clean visual boundary
    padding_lng = (max_lng - min_lng) * 0.02
    padding_lat = (max_lat - min_lat) * 0.02

    west = min_lng - padding_lng
    east = max_lng + padding_lng
    south = min_lat - padding_lat
    north = max_lat + padding_lat

    return [
        [west, north],  # Top-left
        [east, north],  # Top-right
        [east, south],  # Bottom-right
        [west, south],  # Bottom-left
    ]
