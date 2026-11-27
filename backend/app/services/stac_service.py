import json
import os
import time
import requests
from typing import Dict, Any, Tuple, Optional
from datetime import datetime, timedelta
from app.config import settings


class STACService:
    """
    Satellite Pipeline: Queries Copernicus Sentinel-2 Level-2A Earth Observation data.
    Implements automatic high-speed fallback to local cache if STAC query latency > 3s.
    """

    def __init__(self):
        self.stac_url = settings.STAC_API_URL
        self.collection = settings.STAC_COLLECTION
        self.timeout = settings.STAC_TIMEOUT_SECONDS
        self.cache_file = os.path.join(settings.CACHE_DIR, "demo_mp_bhopal.json")

    def query_sentinel2_scene(
        self,
        bbox: Tuple[float, float, float, float],
        max_cloud: float = 10.0,
        force_cache: bool = False
    ) -> Dict[str, Any]:
        """
        Query public STAC API for the most recent cloud-free Sentinel-2 L2A scene.
        bbox: (min_lng, min_lat, max_lng, max_lat)
        """
        if force_cache:
            return self._load_offline_cache("FORCED_BY_REQUEST")

        start_time = time.time()
        end_date = datetime.utcnow()
        start_date = end_date - timedelta(days=30)
        date_range = f"{start_date.strftime('%Y-%m-%dT%H:%M:%SZ')}/{end_date.strftime('%Y-%m-%dT%H:%M:%SZ')}"

        payload = {
            "collections": [self.collection],
            "bbox": list(bbox),
            "datetime": date_range,
            "query": {
                "eo:cloud_cover": {"lt": max_cloud}
            },
            "limit": 10,
            "sortby": [
                {"field": "properties.datetime", "direction": "desc"}
            ]
        }

        try:
            response = requests.post(
                f"{self.stac_url}/search",
                json=payload,
                timeout=self.timeout
            )
            elapsed = time.time() - start_time

            if response.status_code == 200:
                data = response.json()
                features = data.get("features", [])
                for scene in features:
                    props = scene.get("properties", {})
                    assets = scene.get("assets", {})

                    red_href = (assets.get("red") or assets.get("B04") or {}).get("href")
                    nir_href = (assets.get("nir") or assets.get("B08") or {}).get("href")
                    swir_href = (assets.get("swir16") or assets.get("swir") or assets.get("B11") or {}).get("href")
                    scl_href = (assets.get("scl") or assets.get("SCL") or {}).get("href")

                    if all(isinstance(href, str) and href.strip() for href in (red_href, nir_href, swir_href, scl_href)):
                        return {
                            "source": "STAC_LIVE",
                            "satellite": props.get("platform", "Sentinel-2B"),
                            "sensing_date": props.get("datetime", "")[:10] or "2026-11-12",
                            "cloud_cover_pct": round(props.get("eo:cloud_cover", 1.2), 2),
                            "assets": {
                                "red": red_href,
                                "nir": nir_href,
                                "swir": swir_href,
                                "scl": scl_href,
                            },
                            "latency_seconds": round(elapsed, 3),
                        }

                if features:
                    return self._load_offline_cache(
                        "No STAC scene contained all required assets (red, nir, swir, scl)"
                    )
                return self._load_offline_cache("No matching STAC scenes found")
            
            # If no scene found or non-200, use resilient offline cache
            return self._load_offline_cache(f"STAC status: {response.status_code}")

        except (requests.exceptions.Timeout, requests.exceptions.RequestException, Exception) as e:
            # Stage resilience: Never crash the presentation if network fails
            return self._load_offline_cache(f"Fallback triggered: {str(e)}")

    def _load_offline_cache(self, reason: str) -> Dict[str, Any]:
        """Loads illustrative Bhopal, Madhya Pradesh demo fallback metadata."""
        if os.path.exists(self.cache_file):
            try:
                with open(self.cache_file, "r") as f:
                    cached_data = json.load(f)
                return {
                    "source": "OFFLINE_CACHE",
                    "satellite": cached_data.get("satellite", "Copernicus Sentinel-2B"),
                    "sensing_date": cached_data.get("sensing_date", "2026-11-12"),
                    "cloud_cover_pct": cached_data.get("cloud_cover_pct", 1.4),
                    "cached_record": cached_data,
                    "fallback_reason": reason,
                }
            except Exception:
                pass

        # In-memory minimal backup
        return {
            "source": "OFFLINE_CACHE",
            "satellite": "Copernicus Sentinel-2B",
            "sensing_date": "2026-11-12",
            "cloud_cover_pct": 1.4,
            "fallback_reason": reason,
        }


stac_service = STACService()
