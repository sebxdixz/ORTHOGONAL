"""Health check endpoints."""

from datetime import datetime, timezone

from fastapi import APIRouter

from app.core.config import settings
from app.models.responses import HealthResponse


router = APIRouter()


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Health Check",
    description="Check API health status. This endpoint is public.",
)
async def health_check() -> HealthResponse:
    """
    Health check endpoint for monitoring.
    
    Used by:
    - Kubernetes liveness/readiness probes
    - Railway/Render health checks
    - Load balancer health checks
    """
    checks = {
        "database": "ok",  # TODO: Implement actual DB check
        "redis": "ok",     # TODO: Implement actual Redis check
        "llm_provider": "ok",
    }
    
    # Determine overall status
    if all(v == "ok" for v in checks.values()):
        status = "healthy"
        error = None
    elif any(v == "error" for v in checks.values()):
        status = "unhealthy"
        error = "One or more services are unavailable"
    else:
        status = "degraded"
        error = "One or more services are degraded"
    
    return HealthResponse(
        status=status,
        version=settings.app_version,
        timestamp=datetime.now(timezone.utc),
        checks=checks,
        error=error,
    )


@router.get(
    "/",
    summary="Root",
    description="API root endpoint.",
)
async def root():
    """API root - returns basic info."""
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "docs": "/docs",
    }
