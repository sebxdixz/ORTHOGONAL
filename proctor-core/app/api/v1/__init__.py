"""API v1 routes."""

from fastapi import APIRouter

from app.api.v1.health import router as health_router
from app.api.v1.ingest import router as ingest_router
from app.api.v1.admin import router as admin_router
from app.api.v1.reports import router as reports_router


router = APIRouter(prefix="/v1")

# Include sub-routers
router.include_router(health_router, tags=["Health"])
router.include_router(ingest_router, prefix="/ingest", tags=["Ingest"])
router.include_router(admin_router, prefix="/admin", tags=["Admin"])
router.include_router(reports_router, tags=["Reports"])
