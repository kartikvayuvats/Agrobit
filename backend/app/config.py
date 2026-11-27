import os
from pydantic_settings import BaseSettings
from typing import List


class Settings(BaseSettings):
    APP_NAME: str = "Agrobit - Satellite Pipeline API"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = True
    PORT: int = 8000
    HOST: str = "0.0.0.0"

    # CORS origins for Member 1's frontend (Next.js default: localhost:3000)
    CORS_ORIGINS: List[str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "*",
    ]

    # STAC Earth Observation Configuration
    # Default: AWS Earth Search (free, public Sentinel-2 L2A STAC endpoint)
    STAC_API_URL: str = "https://earth-search.aws.element84.com/v1"
    STAC_COLLECTION: str = "sentinel-2-l2a"
    MAX_CLOUD_COVER_PCT: float = 10.0
    STAC_TIMEOUT_SECONDS: float = 3.0  # Fallback to local cache if >3s latency

    # Cache & Static Assets Directory
    BASE_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    CACHE_DIR: str = os.path.join(BASE_DIR, "cache")
    OUTPUT_DIR: str = os.path.join(BASE_DIR, "static", "rasters")

    # Supabase PostGIS Configuration (Member 5)
    SUPABASE_URL: str = "https://ricuwbpwkzkzlaviasce.supabase.co"
    SUPABASE_PUBLISHABLE_KEY: str = "sb_publishable_Mb3xFpyJROpR2ONgsfsqlw_aUP-NcuC"
    USE_LOCAL_MOCK_DB: bool = False
    DB_TIMEOUT_SECONDS: float = 3.0

    # Optional Member 4 Gemini interpreter. Keep the key in backend/.env only.
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"
    GEMINI_TIMEOUT_SECONDS: float = 5.0

    # Illustrative Madhya Pradesh (Bhopal Area) Demo Reference Coordinates [lng, lat]
    MP_DEMO_BHOPAL_COORDINATES: List[List[float]] = [
        [77.4080, 23.2640],
        [77.4170, 23.2640],
        [77.4170, 23.2560],
        [77.4080, 23.2560],
        [77.4080, 23.2640],
    ]

    class Config:
        env_file = ".env"
        extra = "ignore"


settings = Settings()
