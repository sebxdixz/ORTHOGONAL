"""API routes and dependencies."""

from app.api.deps import get_tenant, get_proctor_service, get_tenant_service

__all__ = [
    "get_tenant",
    "get_proctor_service",
    "get_tenant_service",
]
