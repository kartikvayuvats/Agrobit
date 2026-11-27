import json
import os
import requests
from typing import Dict, Any, List
from app.config import settings


class DatabaseService:
    """
    Supabase PostGIS Persistence Client (Member 5 Track):
    Queries historical satellite scans and spatial scouting pins via Supabase REST API,
    with automatic local JSON fallback if offline or USE_LOCAL_MOCK_DB=true.
    """

    def __init__(self):
        self.base_url = settings.SUPABASE_URL.rstrip("/")
        self.api_key = settings.SUPABASE_PUBLISHABLE_KEY
        self.timeout = settings.DB_TIMEOUT_SECONDS
        self.cache_file = os.path.join(settings.CACHE_DIR, "demo_mp_bhopal.json")

    def _headers(self) -> Dict[str, str]:
        return {
            "apikey": self.api_key,
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    def get_parcel_history(self, field_code: str = "MP_DEMO_PARCEL") -> Dict[str, Any]:
        """Fetch time-series satellite scans for a parcel, ordered chronologically."""
        if not settings.USE_LOCAL_MOCK_DB and self.base_url and self.api_key:
            try:
                resp = requests.get(
                    f"{self.base_url}/rest/v1/satellite_scans_view",
                    headers=self._headers(),
                    params={
                        "field_code": f"eq.{field_code}",
                        "order": "sensing_date.asc",
                    },
                    timeout=self.timeout,
                )
                if resp.status_code == 200:
                    scans = resp.json()
                    if scans:
                        return {
                            "field_code": field_code,
                            "source": "SUPABASE_POSTGIS",
                            "count": len(scans),
                            "scans": scans,
                        }
            except requests.RequestException:
                pass

        return self._fallback_history(field_code)

    def get_parcel_pins(self, field_code: str = "MP_DEMO_PARCEL") -> Dict[str, Any]:
        """Fetch spatial scouting pins for a parcel from PostGIS."""
        if not settings.USE_LOCAL_MOCK_DB and self.base_url and self.api_key:
            try:
                resp = requests.get(
                    f"{self.base_url}/rest/v1/scouting_pins_view",
                    headers=self._headers(),
                    params={
                        "field_code": f"eq.{field_code}",
                        "order": "pin_number.asc",
                    },
                    timeout=self.timeout,
                )
                if resp.status_code == 200:
                    raw_pins = resp.json()
                    if raw_pins:
                        formatted = [
                            {
                                "id": p.get("id"),
                                "pin_number": p.get("pin_number"),
                                "pin_type": p.get("pin_type"),
                                "severity": p.get("severity"),
                                "coordinates": [p.get("lng"), p.get("lat")],
                                "title": p.get("title"),
                                "notes": p.get("notes"),
                                "estimated_loss_usd": p.get("estimated_loss_usd"),
                                "is_resolved": p.get("is_resolved", False),
                            }
                            for p in raw_pins
                        ]
                        return {
                            "field_code": field_code,
                            "source": "SUPABASE_POSTGIS",
                            "count": len(formatted),
                            "pins": formatted,
                        }
            except requests.RequestException:
                pass

        return self._fallback_pins(field_code)

    def _fallback_history(self, field_code: str) -> Dict[str, Any]:
        fallback_scans: List[Dict[str, Any]] = [
            {"sensing_date": "2026-10-18", "satellite_name": "SENTINEL-2B", "cloud_cover_pct": 2.1, "mean_ndvi": 0.795, "mean_ndwi": 0.382, "stress_zone_pct": 3.2, "source": "LOCAL_FALLBACK"},
            {"sensing_date": "2026-10-28", "satellite_name": "SENTINEL-2A", "cloud_cover_pct": 1.8, "mean_ndvi": 0.778, "mean_ndwi": 0.354, "stress_zone_pct": 5.6, "source": "LOCAL_FALLBACK"},
            {"sensing_date": "2026-11-07", "satellite_name": "SENTINEL-2B", "cloud_cover_pct": 0.9, "mean_ndvi": 0.755, "mean_ndwi": 0.330, "stress_zone_pct": 8.1, "source": "LOCAL_FALLBACK"},
            {"sensing_date": "2026-11-12", "satellite_name": "SENTINEL-2C", "cloud_cover_pct": 0.0, "mean_ndvi": 0.742, "mean_ndwi": 0.318, "stress_zone_pct": 10.2, "source": "LOCAL_FALLBACK"},
        ]
        return {
            "field_code": field_code,
            "source": "LOCAL_FALLBACK",
            "count": len(fallback_scans),
            "scans": fallback_scans,
        }

    def _fallback_pins(self, field_code: str) -> Dict[str, Any]:
        pins = []
        if os.path.exists(self.cache_file):
            try:
                with open(self.cache_file, "r") as f:
                    pins = json.load(f).get("scouting_pins", [])
            except Exception:
                pass
        return {
            "field_code": field_code,
            "source": "LOCAL_FALLBACK",
            "count": len(pins),
            "pins": pins,
        }


db_service = DatabaseService()
