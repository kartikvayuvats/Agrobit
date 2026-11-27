from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.config import settings
from app.routers.health import router as health_router
from app.routers.analysis import router as analysis_router
from app.routers.export import router as export_router
from app.routers.parcels import router as parcels_router

# Initialize FastAPI application
app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Zero-Hardware Satellite Precision Farming & Autonomous Yield-Risk Engine API",
    docs_url="/docs",
    redoc_url="/redoc",
)

# Enable CORS for Member 1's Next.js frontend (localhost:3000)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register API Routers
app.include_router(health_router)
app.include_router(analysis_router)
app.include_router(export_router)
app.include_router(parcels_router)


@app.get("/")
async def root():
    return {
        "message": f"Welcome to {settings.APP_NAME}",
        "docs": "/docs",
        "health": "/api/health",
        "analyze": "POST /api/analyze-field"
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host=settings.HOST, port=settings.PORT, reload=settings.DEBUG)
