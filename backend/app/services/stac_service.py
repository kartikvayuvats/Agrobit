
import json
import os
import time
import requests

from typing import Dict, Any, Tuple
from datetime import datetime, timedelta

from app.config import settings


class STACService:
    """
    Queries Copernicus Sentinel-2 Level-2A imagery through
    AWS Earth Search.

    Handles Earth Search's BOA offset metadata so that an
    offset already applied during COG conversion is not
    accidentally applied a second time.
    """

    def __init__(self):
        self.stac_url = settings.STAC_API_URL
        self.collection = settings.STAC_COLLECTION
        self.timeout = settings.STAC_TIMEOUT_SECONDS

        self.cache_file = os.path.join(
            settings.CACHE_DIR,
            "demo_mp_bhopal.json"
        )

    @staticmethod
    def _get_reflectance_calibration(
        asset: Dict[str, Any],
        item_properties: Dict[str, Any],
        band_name: str,
    ) -> Dict[str, float]:
        """
        Read scale and offset from STAC metadata.

        Earth Search may indicate that the BOA offset was
        already applied during COG conversion.

        If earthsearch:boa_offset_applied is True, do not
        apply the offset again.
        """

        bands = asset.get("raster:bands", [])

        if not bands:
            raise ValueError(
                f"Missing raster:bands for {band_name}."
            )

        band = bands[0]

        scale = float(band.get("scale", 0.0001))
        metadata_offset = float(band.get("offset", 0.0))

        if not scale > 0:
            raise ValueError(
                f"Invalid scale for {band_name}: {scale}"
            )

        if not all(
            map(
                lambda x: x == x and abs(x) != float("inf"),
                [scale, metadata_offset],
            )
        ):
            raise ValueError(
                f"Non-finite calibration for {band_name}."
            )

        boa_applied = item_properties.get(
            "earthsearch:boa_offset_applied"
        )

        print(
            f"[Earth Search] {band_name} "
            f"BOA offset already applied: {boa_applied}"
        )

        if boa_applied is True:
            offset = 0.0

        elif boa_applied is False:
            offset = metadata_offset

        else:
            # No provider-level flag: retain the asset's
            # own STAC calibration metadata.
            offset = metadata_offset

            print(
                f"[Calibration Warning] "
                f"No earthsearch:boa_offset_applied property "
                f"for {band_name}; using asset offset."
            )

        print(
            f"[Calibration] {band_name}: "
            f"scale={scale}, offset={offset}, "
            f"metadata_offset={metadata_offset}"
        )

        return {
            "scale": scale,
            "offset": offset,
        }

    def query_sentinel2_scene(
        self,
        bbox: Tuple[float, float, float, float],
        max_cloud: float = 10.0,
        force_cache: bool = False
    ) -> Dict[str, Any]:

        if force_cache:
            return self._load_offline_cache(
                "FORCED_BY_REQUEST"
            )

        start_time = time.time()

        end_date = datetime.utcnow()
        start_date = end_date - timedelta(days=30)

        date_range = (
            f"{start_date.strftime('%Y-%m-%dT%H:%M:%SZ')}/"
            f"{end_date.strftime('%Y-%m-%dT%H:%M:%SZ')}"
        )

        payload = {
            "collections": [self.collection],
            "bbox": list(bbox),
            "datetime": date_range,
            "query": {
                "eo:cloud_cover": {
                    "lt": max_cloud
                }
            },
            "limit": 10,
            "sortby": [
                {
                    "field": "properties.datetime",
                    "direction": "desc"
                }
            ]
        }

        try:
            response = requests.post(
                f"{self.stac_url}/search",
                json=payload,
                timeout=self.timeout
            )

            elapsed = time.time() - start_time

            if response.status_code != 200:
                return self._load_offline_cache(
                    f"STAC status: {response.status_code}"
                )

            data = response.json()
            features = data.get("features", [])

            for scene in features:

                props = scene.get("properties", {})
                assets = scene.get("assets", {})

                print("\n--- SOURCE PRODUCT DIAGNOSTICS ---")
                print("Item ID:", scene.get("id"))
                print("Collection:", scene.get("collection"))

                for key in [
                    "datetime",
                    "platform",
                    "instruments",
                    "processing:baseline",
                    "s2:processing_baseline",
                    "s2:product_uri",
                    "proj:epsg",
                    "earthsearch:boa_offset_applied",
                ]:
                    print(
                        f"{key}:",
                        props.get(key)
                    )

                print("\n--- STAC ASSET DIAGNOSTICS ---")
                print(
                    "Available asset names:",
                    list(assets.keys())
                )

                for asset_name in [
                    "red",
                    "nir",
                    "swir16",
                    "scl",
                    "B04",
                    "B08",
                    "B11",
                    "SCL"
                ]:
                    if asset_name in assets:
                        asset = assets[asset_name]

                        print(f"\nAsset: {asset_name}")
                        print("Title:", asset.get("title"))
                        print("Roles:", asset.get("roles"))
                        print(
                            "Raster bands:",
                            asset.get("raster:bands")
                        )

                # Select assets.

                red_asset = (
                    assets.get("red")
                    or assets.get("B04")
                    or {}
                )

                nir_asset = (
                    assets.get("nir")
                    or assets.get("B08")
                    or {}
                )

                swir_asset = (
                    assets.get("swir16")
                    or assets.get("swir")
                    or assets.get("B11")
                    or {}
                )

                scl_asset = (
                    assets.get("scl")
                    or assets.get("SCL")
                    or {}
                )

                red_href = red_asset.get("href")
                nir_href = nir_asset.get("href")
                swir_href = swir_asset.get("href")
                scl_href = scl_asset.get("href")

                if not all(
                    isinstance(href, str) and href.strip()
                    for href in (
                        red_href,
                        nir_href,
                        swir_href,
                        scl_href
                    )
                ):
                    continue

                # Extract calibration using item-level metadata.

                try:
                    reflectance_metadata = {
                        "red": self._get_reflectance_calibration(
                            red_asset,
                            props,
                            "red",
                        ),
                        "nir": self._get_reflectance_calibration(
                            nir_asset,
                            props,
                            "nir",
                        ),
                        "swir": self._get_reflectance_calibration(
                            swir_asset,
                            props,
                            "swir",
                        )
                    }

                except (ValueError, TypeError) as error:
                    print(
                        "Calibration metadata error:",
                        error
                    )
                    continue

                print("\n--- FINAL REFLECTANCE CALIBRATION ---")
                print(reflectance_metadata)

                return {
                    "source": "STAC_LIVE",

                    "satellite": props.get(
                        "platform",
                        "Sentinel-2"
                    ),

                    "sensing_date": (
                        props.get("datetime", "")[:10]
                        or "Unknown"
                    ),

                    "cloud_cover_pct": round(
                        props.get("eo:cloud_cover", 0.0),
                        2
                    ),

                    "assets": {
                        "red": red_href,
                        "nir": nir_href,
                        "swir": swir_href,
                        "scl": scl_href
                    },

                    "reflectance_metadata": reflectance_metadata,

                    "latency_seconds": round(
                        elapsed,
                        3
                    )
                }

            return self._load_offline_cache(
                "No suitable STAC scene with required assets "
                "and calibration metadata"
            )

        except Exception as error:
            print("\nSTAC query error:", str(error))

            return self._load_offline_cache(
                f"Fallback triggered: {str(error)}"
            )

    def _load_offline_cache(
        self,
        reason: str
    ) -> Dict[str, Any]:

        if os.path.exists(self.cache_file):
            try:
                with open(self.cache_file, "r") as file:
                    cached_data = json.load(file)

                return {
                    "source": "OFFLINE_CACHE",

                    "satellite": cached_data.get(
                        "satellite",
                        "Copernicus Sentinel-2"
                    ),

                    "sensing_date": cached_data.get(
                        "sensing_date",
                        "Unknown"
                    ),

                    "cloud_cover_pct": cached_data.get(
                        "cloud_cover_pct",
                        1.4
                    ),

                    "cached_record": cached_data,
                    "fallback_reason": reason
                }

            except Exception as error:
                print("Cache read error:", str(error))

        return {
            "source": "OFFLINE_CACHE",
            "satellite": "Copernicus Sentinel-2",
            "sensing_date": "Unknown",
            "cloud_cover_pct": 1.4,
            "fallback_reason": reason
        }


stac_service = STACService()
