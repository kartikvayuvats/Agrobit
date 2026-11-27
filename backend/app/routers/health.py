from fastapi import APIRouter
from app.config import settings

router = APIRouter(tags=["Health"])


@router.get("/api/health")
async def health_check():
    """Health check endpoint to verify backend operational readiness."""
    return {
        "status": "online",
        "service": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "satellite_pipeline": "Copernicus Sentinel-2 L2A",
        "stac_endpoint": settings.STAC_API_URL,
        "cache_resilience": "READY (Illustrative Bhopal, MP demo fallback pre-loaded)"
    }
