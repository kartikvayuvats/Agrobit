from fastapi import APIRouter, Query
from app.services.db_service import db_service

router = APIRouter(tags=["Parcels & History"])


@router.get("/api/parcels/history")
async def get_parcel_history(
    field_code: str = Query(default="MP_DEMO_PARCEL", description="Parcel field code")
):
    """Retrieve historical satellite passes for a parcel (powers the frontend time slider)."""
    return db_service.get_parcel_history(field_code=field_code)


@router.get("/api/parcels/pins")
async def get_parcel_pins(
    field_code: str = Query(default="MP_DEMO_PARCEL", description="Parcel field code")
):
    """Retrieve geo-tagged field scouting pins stored in PostGIS."""
    return db_service.get_parcel_pins(field_code=field_code)
