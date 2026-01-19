"""FastAPI dependencies for injection."""

from typing import Annotated

from fastapi import Depends, Request

from app.models.tenant import TenantConfig
from app.services.tenant import TenantService
from app.services.proctor import ProctorService
from app.core.exceptions import AuthenticationError


# Singleton services
_tenant_service: TenantService | None = None
_proctor_service: ProctorService | None = None


def get_tenant_service() -> TenantService:
    """Get TenantService instance."""
    global _tenant_service
    if _tenant_service is None:
        _tenant_service = TenantService()
    return _tenant_service


def get_proctor_service() -> ProctorService:
    """Get ProctorService instance."""
    global _proctor_service
    if _proctor_service is None:
        _proctor_service = ProctorService()
    return _proctor_service


def get_tenant(request: Request) -> TenantConfig:
    """
    Get the current tenant from request state.
    
    This dependency should be used after TenantMiddleware has run.
    
    Raises:
        AuthenticationError: If no tenant is available
    """
    tenant = getattr(request.state, "tenant", None)
    
    if tenant is None:
        raise AuthenticationError(
            code="TENANT_NOT_RESOLVED",
            message="Tenant could not be resolved from request",
        )
    
    return tenant


def get_optional_tenant(request: Request) -> TenantConfig | None:
    """Get the current tenant, or None if not available."""
    return getattr(request.state, "tenant", None)


def is_admin_request(request: Request) -> bool:
    """Check if this is an admin request."""
    return getattr(request.state, "is_admin", False)


# Type aliases for cleaner endpoint signatures
TenantDep = Annotated[TenantConfig, Depends(get_tenant)]
TenantServiceDep = Annotated[TenantService, Depends(get_tenant_service)]
ProctorServiceDep = Annotated[ProctorService, Depends(get_proctor_service)]
