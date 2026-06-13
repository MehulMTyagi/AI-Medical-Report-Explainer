from fastapi import APIRouter

from lablens_api.api.routes import auth, health, markers, reports

api_router = APIRouter()
api_router.include_router(health.router, tags=["health"])
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(markers.router, prefix="/markers", tags=["markers"])
api_router.include_router(reports.router, prefix="/reports", tags=["reports"])
