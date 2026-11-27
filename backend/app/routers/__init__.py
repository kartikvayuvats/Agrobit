from app.routers.health import router as health_router
from app.routers.analysis import router as analysis_router
from app.routers.export import router as export_router
from app.routers.parcels import router as parcels_router

__all__ = ["health_router", "analysis_router", "export_router", "parcels_router"]
