
import io
import base64

import numpy as np
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import rasterio

from rasterio.mask import mask as rasterio_mask
from rasterio.warp import (
    transform_geom,
    reproject,
    Resampling,
    transform as warp_transform,
)

from typing import List, Dict, Any, Optional, Tuple


# ---------------------------------------------------------
# 1. READ AND VALIDATE CALIBRATION METADATA
# ---------------------------------------------------------

def _read_reflectance_metadata(
    src,
    reflectance_metadata: Optional[Dict[str, Any]] = None,
    band_name: Optional[str] = None,
) -> Tuple[float, float]:

    """
    Read reflectance scale and offset.

    Priority:
    1. STAC calibration metadata
    2. Rasterio scale and offset metadata

    Formula:
    Reflectance = DN * scale + offset

    IMPORTANT:
    This function validates metadata but does not guess
    or automatically change calibration values.
    """

    if (
        reflectance_metadata
        and band_name
        and band_name in reflectance_metadata
    ):

        calibration = reflectance_metadata[band_name]

        scale = calibration.get("scale")
        offset = calibration.get("offset")

        if scale is None or offset is None:
            raise ValueError(
                f"Incomplete STAC calibration for {band_name}."
            )

        scale = float(scale)
        offset = float(offset)

        if not np.isfinite(scale) or scale <= 0:
            raise ValueError(
                f"Invalid STAC scale for {band_name}: {scale}"
            )

        if not np.isfinite(offset):
            raise ValueError(
                f"Invalid STAC offset for {band_name}: {offset}"
            )

        print(
            f"[Calibration] {band_name}: "
            "Using STAC metadata."
        )

        return scale, offset

    scales = src.scales
    offsets = src.offsets

    scale = float(scales[0]) if scales else 1.0
    offset = float(offsets[0]) if offsets else 0.0

    if not np.isfinite(scale) or scale <= 0:
        raise ValueError(
            f"Invalid raster scale: {scale}"
        )

    if not np.isfinite(offset):
        raise ValueError(
            f"Invalid raster offset: {offset}"
        )

    print(
        f"[Calibration] {band_name}: "
        "Using Rasterio metadata."
    )

    return scale, offset


# ---------------------------------------------------------
# 2. APPLY REFLECTANCE SCALING
# ---------------------------------------------------------

def _apply_reflectance_scaling(
    data: np.ndarray,
    scale: float,
    offset: float,
) -> np.ndarray:

    """
    Apply scale and offset to raster pixel values.

    Invalid pixels remain NaN.
    """

    result = np.asarray(
        data,
        dtype=np.float32
    ).copy()

    valid = np.isfinite(result)

    result[valid] = (
        result[valid] * scale + offset
    )

    result[~np.isfinite(result)] = np.nan

    return result


# ---------------------------------------------------------
# 3. PRINT INTERNAL RASTER INFORMATION
# ---------------------------------------------------------

def _print_raster_diagnostics(src):

    print("\n--- INTERNAL RASTER TAGS ---")

    print("File:", src.name)
    print("Dataset tags:", src.tags())
    print("Band tags:", src.tags(1))
    print("Scale:", src.scales)
    print("Offset:", src.offsets)
    print("Bounds:", src.bounds)
    print("CRS:", src.crs)
    print("Data types:", src.dtypes)
    print("Nodata:", src.nodata)


# ---------------------------------------------------------
# 4. PRINT PIXEL VALUE DIAGNOSTICS
# ---------------------------------------------------------

def _print_pixel_stats(
    label: str,
    data: np.ndarray,
    mask=None,
):

    values = np.asarray(
        data,
        dtype=np.float32
    )

    if mask is not None:
        values = values[mask]

    values = values[np.isfinite(values)]

    print(f"\n--- {label} ---")

    if values.size == 0:
        print("No valid pixels found.")
        return

    print("Pixel count:", values.size)
    print("Minimum:", float(np.min(values)))
    print("Maximum:", float(np.max(values)))
    print("Mean:", float(np.mean(values)))


# ---------------------------------------------------------
# 5. CLIP RED REFERENCE BAND
# ---------------------------------------------------------

def _clip_reference_band(
    url: str,
    polygon_geojson: Dict[str, Any],
    reflectance_metadata: Optional[Dict[str, Any]] = None,
) -> Tuple[np.ndarray, np.ndarray, Any, Any]:

    """
    Open Red band and clip it to the field polygon.

    Red is the reference 10m raster grid.

    Returns:
        data
        valid_mask
        transform
        CRS
    """

    with rasterio.open(url) as src:

        if src.crs is None:
            raise ValueError(
                f"Reference raster has no CRS: {url}"
            )

        _print_raster_diagnostics(src)

        scale, offset = _read_reflectance_metadata(
            src,
            reflectance_metadata,
            "red",
        )

        print("\n--- RED BAND CALIBRATION ---")
        print("Applied scale:", scale)
        print("Applied offset:", offset)

        reprojected_geom = transform_geom(
            "EPSG:4326",
            src.crs,
            polygon_geojson,
        )

        clipped, out_transform = rasterio_mask(
            src,
            [reprojected_geom],
            crop=True,
            all_touched=True,
            filled=False,
        )

        data = np.asarray(
            clipped.data[0],
            dtype=np.float32
        )

        valid_mask = ~np.ma.getmaskarray(clipped)[0]

        if src.nodata is not None:

            if np.isnan(src.nodata):
                valid_mask &= np.isfinite(data)

            else:
                valid_mask &= data != src.nodata

        valid_mask &= np.isfinite(data)

        if not np.any(valid_mask):
            raise ValueError(
                "Clipped Red band has no valid pixels."
            )

        data[~valid_mask] = np.nan

        _print_pixel_stats(
            "RED RAW VALUES BEFORE CALIBRATION",
            data,
            valid_mask,
        )

        data = _apply_reflectance_scaling(
            data,
            scale,
            offset,
        )

        data[~valid_mask] = np.nan

        _print_pixel_stats(
            "RED VALUES AFTER CALIBRATION",
            data,
            valid_mask,
        )

        return (
            data,
            valid_mask,
            out_transform,
            src.crs,
        )


# ---------------------------------------------------------
# 6. SCL CLOUD AND SHADOW CLASSES
# ---------------------------------------------------------

# Sentinel-2 Scene Classification Layer:
# 0  = No Data
# 1  = Saturated/Defective
# 2  = Dark Area Pixels
# 3  = Cloud Shadows
# 4  = Vegetation
# 5  = Bare Soil
# 6  = Water
# 7  = Unclassified
# 8  = Cloud Medium Probability
# 9  = Cloud High Probability
# 10 = Thin Cirrus
# 11 = Snow or Ice

_SCL_EXCLUDED_CLASSES = (
    0, 1, 3, 7, 8, 9, 10, 11
)


# ---------------------------------------------------------
# 7. ALIGN SECONDARY BANDS
# ---------------------------------------------------------

def _align_band_to_reference(
    url: str,
    dst_shape: Tuple[int, int],
    dst_transform: Any,
    dst_crs: Any,
    resampling: Resampling = Resampling.bilinear,
    apply_scaling: bool = True,
    reflectance_metadata: Optional[Dict[str, Any]] = None,
    band_name: Optional[str] = None,
) -> Tuple[np.ndarray, np.ndarray]:

    """
    Reproject a secondary raster onto the Red reference grid.

    Reflectance bands:
        NIR
        SWIR

    Categorical band:
        SCL
    """

    with rasterio.open(url) as src:

        if src.crs is None:
            raise ValueError(
                f"Secondary raster has no CRS: {url}"
            )

        _print_raster_diagnostics(src)

        if apply_scaling:

            scale, offset = _read_reflectance_metadata(
                src,
                reflectance_metadata,
                band_name,
            )

            print(
                f"\n--- {band_name.upper()} BAND CALIBRATION ---"
            )

            print("Applied scale:", scale)
            print("Applied offset:", offset)

        dst_array = np.full(
            dst_shape,
            np.nan,
            dtype=np.float32,
        )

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

        if apply_scaling:

            _print_pixel_stats(
                f"{band_name.upper()} RAW VALUES BEFORE CALIBRATION",
                dst_array,
                valid_mask,
            )

            dst_array = _apply_reflectance_scaling(
                dst_array,
                scale,
                offset,
            )

            valid_mask &= np.isfinite(dst_array)

            _print_pixel_stats(
                f"{band_name.upper()} VALUES AFTER CALIBRATION",
                dst_array,
                valid_mask,
            )

        dst_array[~valid_mask] = np.nan

        return dst_array, valid_mask


# ---------------------------------------------------------
# 8. FETCH AND CLIP SENTINEL-2 BANDS
# ---------------------------------------------------------

def fetch_and_clip_sentinel2_bands(
    assets: Dict[str, Optional[str]],
    polygon_geojson: Dict[str, Any],
    reflectance_metadata: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:

    """
    Read Red, NIR, SWIR and SCL Sentinel-2 assets.

    Align all bands to the Red reference grid.

    Apply STAC calibration to reflectance bands.
    Apply cloud, shadow and nodata masks.
    """

    required_keys = (
        "red",
        "nir",
        "swir",
        "scl",
    )

    missing = [
        key
        for key in required_keys
        if not assets.get(key)
    ]

    if missing:
        raise ValueError(
            "Missing required STAC asset URL(s): "
            + ", ".join(missing)
        )

    if reflectance_metadata is None:
        reflectance_metadata = {}

    print("\n--- RECEIVED STAC CALIBRATION ---")
    print(reflectance_metadata)

    with rasterio.Env(
        GDAL_HTTP_TIMEOUT="10",
        GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR",
    ):

        # RED: reference grid

        red_data, red_valid, ref_transform, ref_crs = (
            _clip_reference_band(
                assets["red"],
                polygon_geojson,
                reflectance_metadata,
            )
        )

        # NIR: align to Red grid

        nir_data, nir_valid = _align_band_to_reference(
            assets["nir"],
            red_data.shape,
            ref_transform,
            ref_crs,
            resampling=Resampling.bilinear,
            apply_scaling=True,
            reflectance_metadata=reflectance_metadata,
            band_name="nir",
        )

        # SWIR: align to Red grid

        swir_data, swir_valid = _align_band_to_reference(
            assets["swir"],
            red_data.shape,
            ref_transform,
            ref_crs,
            resampling=Resampling.bilinear,
            apply_scaling=True,
            reflectance_metadata=reflectance_metadata,
            band_name="swir",
        )

        # SCL: categorical data, no scaling

        scl_data, scl_valid = _align_band_to_reference(
            assets["scl"],
            red_data.shape,
            ref_transform,
            ref_crs,
            resampling=Resampling.nearest,
            apply_scaling=False,
        )

    # Convert SCL to integer classes.

    scl_classes = np.where(
        scl_valid,
        scl_data,
        0,
    ).astype(np.int32)

    # SCL distribution

    print("\n--- SCL CLASS DISTRIBUTION ---")

    unique_classes, class_counts = np.unique(
        scl_classes[scl_valid],
        return_counts=True,
    )

    total_scl_pixels = int(np.sum(scl_valid))

    print("Total SCL pixels:", total_scl_pixels)

    for class_id, count in zip(
        unique_classes,
        class_counts,
    ):

        percentage = (
            count / total_scl_pixels * 100
            if total_scl_pixels > 0
            else 0
        )

        print(
            f"SCL Class {class_id}: "
            f"{count} pixels "
            f"({percentage:.2f}%)"
        )

    # Remove cloud, shadow, snow and invalid classes.

    scl_clear = (
        scl_valid
        & ~np.isin(
            scl_classes,
            _SCL_EXCLUDED_CLASSES,
        )
    )

    print("\n--- SCL MASK SUMMARY ---")
    print("SCL valid pixels:", int(np.sum(scl_valid)))
    print("SCL clear pixels:", int(np.sum(scl_clear)))
    print(
        "SCL excluded pixels:",
        int(np.sum(scl_valid & ~scl_clear)),
    )

    # Combine masks from all bands.

    valid_mask = (
        red_valid
        & nir_valid
        & swir_valid
        & scl_clear
    )

    if not np.any(valid_mask):
        raise ValueError(
            "No valid pixels remain after raster and SCL masking."
        )

    # Mask invalid observations.

    red_data[~valid_mask] = np.nan
    nir_data[~valid_mask] = np.nan
    swir_data[~valid_mask] = np.nan

    # Final reflectance diagnostics.

    print("\n--- FINAL REFLECTANCE DIAGNOSTICS ---")

    _print_pixel_stats(
        "FINAL RED REFLECTANCE",
        red_data,
        valid_mask,
    )

    _print_pixel_stats(
        "FINAL NIR REFLECTANCE",
        nir_data,
        valid_mask,
    )

    _print_pixel_stats(
        "FINAL SWIR REFLECTANCE",
        swir_data,
        valid_mask,
    )

    print("Valid pixels:", int(np.sum(valid_mask)))

    # Report negative reflectance counts.
    # Do not silently modify or clip reflectance.

    print("\n--- NEGATIVE REFLECTANCE CHECK ---")

    print(
        "Negative Red pixels:",
        int(np.sum(valid_mask & (red_data < 0))),
    )

    print(
        "Negative NIR pixels:",
        int(np.sum(valid_mask & (nir_data < 0))),
    )

    print(
        "Negative SWIR pixels:",
        int(np.sum(valid_mask & (swir_data < 0))),
    )

    return {
        "red": red_data,
        "nir": nir_data,
        "swir": swir_data,
        "valid_mask": valid_mask,
        "transform": ref_transform,
        "crs": ref_crs,
        "shape": red_data.shape,
    }


# ---------------------------------------------------------
# 9. GENERATE COLOURED NDVI & NDWI IMAGES
# ---------------------------------------------------------

def _render_index_colored_png_base64(
    index_array: np.ndarray,
    vmin: float,
    vmax: float,
    colormap_name: str,
    valid_mask: Optional[np.ndarray] = None,
) -> str:
    """Render a 2D spectral index array as a transparent PNG data URI."""
    arr = np.asarray(index_array, dtype=np.float32)

    safe_vals = np.where(np.isfinite(arr), arr, vmin)
    norm_vals = np.clip((safe_vals - vmin) / (vmax - vmin), 0.0, 1.0)

    cmap = plt.get_cmap(colormap_name)
    rgba = cmap(norm_vals)

    alpha_mask = np.isfinite(arr)
    if valid_mask is not None:
        alpha_mask &= np.asarray(valid_mask, dtype=bool)

    rgba[..., 3] = np.where(alpha_mask, 0.82, 0.0)

    buf = io.BytesIO()
    plt.imsave(buf, rgba, format="png")
    buf.seek(0)
    img_b64 = base64.b64encode(buf.read()).decode("utf-8")
    buf.close()

    return f"data:image/png;base64,{img_b64}"


def generate_ndvi_colored_png_base64(
    ndvi_array: np.ndarray,
    colormap_name: str = "RdYlGn",
    valid_mask: Optional[np.ndarray] = None,
) -> str:
    """
    Render NDVI as a transparent PNG for map overlay.
    """
    return _render_index_colored_png_base64(
        index_array=ndvi_array,
        vmin=0.20,
        vmax=0.85,
        colormap_name=colormap_name,
        valid_mask=valid_mask,
    )


def generate_ndwi_colored_png_base64(
    ndwi_array: np.ndarray,
    colormap_name: str = "RdYlBu",
    valid_mask: Optional[np.ndarray] = None,
) -> str:
    """
    Render NDWI as a transparent PNG for map overlay.
    """
    return _render_index_colored_png_base64(
        index_array=ndwi_array,
        vmin=-0.30,
        vmax=0.55,
        colormap_name=colormap_name,
        valid_mask=valid_mask,
    )


# ---------------------------------------------------------
# 10. CALCULATE RASTER MAPBOX BOUNDS
# ---------------------------------------------------------

def calculate_raster_mapbox_bounds(
    raster_transform: Any,
    shape: Tuple[int, int],
    src_crs: Any,
) -> List[List[float]]:

    """
    Calculate four-corner Mapbox image coordinates.
    """

    height, width = shape

    tl_x, tl_y = raster_transform * (0, 0)
    tr_x, tr_y = raster_transform * (width, 0)
    br_x, br_y = raster_transform * (width, height)
    bl_x, bl_y = raster_transform * (0, height)

    xs = [
        tl_x,
        tr_x,
        br_x,
        bl_x,
    ]

    ys = [
        tl_y,
        tr_y,
        br_y,
        bl_y,
    ]

    lngs, lats = warp_transform(
        src_crs,
        "EPSG:4326",
        xs,
        ys,
    )

    return [
        [
            float(lngs[i]),
            float(lats[i]),
        ]
        for i in range(4)
    ]


# ---------------------------------------------------------
# 11. CALCULATE MAPBOX IMAGE BOUNDS FROM POLYGON
# ---------------------------------------------------------

def calculate_mapbox_image_bounds(
    coordinates: List[List[float]],
) -> List[List[float]]:

    """
    Calculate four-corner Mapbox bounds from polygon coordinates.
    """

    lngs = [
        pt[0]
        for pt in coordinates
    ]

    lats = [
        pt[1]
        for pt in coordinates
    ]

    min_lng, max_lng = min(lngs), max(lngs)
    min_lat, max_lat = min(lats), max(lats)

    padding_lng = (
        max_lng - min_lng
    ) * 0.02

    padding_lat = (
        max_lat - min_lat
    ) * 0.02

    west = min_lng - padding_lng
    east = max_lng + padding_lng

    south = min_lat - padding_lat
    north = max_lat + padding_lat

    return [
        [west, north],
        [east, north],
        [east, south],
        [west, south],
    ]
