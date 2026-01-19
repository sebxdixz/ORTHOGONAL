"""Admin endpoints for tenant management."""

from datetime import datetime, timezone

from fastapi import APIRouter, Request, HTTPException, status
import structlog

from app.api.deps import TenantServiceDep
from app.core.exceptions import AuthorizationError, NotFoundError, ValidationError
from app.models.requests import CreateTenantRequest, UpdateTenantRequest
from app.models.responses import TenantResponse, TenantAPIKeys


router = APIRouter()
logger = structlog.get_logger(__name__)


def require_admin(request: Request) -> None:
    """Verify request is from admin."""
    if not getattr(request.state, "is_admin", False):
        raise AuthorizationError(
            code="ADMIN_REQUIRED",
            message="Admin API key required for this endpoint",
        )


@router.post(
    "/tenant",
    response_model=TenantResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create Tenant",
    description="Create a new tenant (client). Requires admin API key.",
)
async def create_tenant(
    request: Request,
    tenant_request: CreateTenantRequest,
    tenant_service: TenantServiceDep,
) -> TenantResponse:
    """
    Create a new tenant with their configuration.
    
    Returns the created tenant info including API keys.
    """
    require_admin(request)
    
    logger.info(
        "creating_tenant",
        name=tenant_request.name,
        slug=tenant_request.slug,
        plan=tenant_request.plan,
    )
    
    # Check if slug already exists
    # TODO: Implement proper duplicate check
    
    try:
        tenant_config, api_keys = await tenant_service.create_tenant(
            name=tenant_request.name,
            slug=tenant_request.slug,
            contact_email=tenant_request.contact_email,
            config=tenant_request.config,
            plan=tenant_request.plan,
        )
        
        return TenantResponse(
            tenant_id=tenant_config.tenant_id,
            name=tenant_config.tenant_name,
            slug=tenant_config.tenant_slug,
            plan=tenant_config.plan,
            is_active=tenant_config.is_active,
            api_keys=TenantAPIKeys(
                live=api_keys["live"],
                test=api_keys.get("test"),
            ),
            created_at=datetime.now(timezone.utc),
        )
        
    except Exception as e:
        logger.exception("tenant_creation_failed")
        raise ValidationError(
            code="TENANT_CREATION_FAILED",
            message="Failed to create tenant",
            details={"error": str(e)},
        )


@router.get(
    "/tenant/{tenant_id}",
    response_model=TenantResponse,
    summary="Get Tenant",
    description="Get tenant details by ID. Requires admin API key.",
)
async def get_tenant(
    request: Request,
    tenant_id: str,
    tenant_service: TenantServiceDep,
) -> TenantResponse:
    """Get tenant details."""
    require_admin(request)
    
    tenant_config = await tenant_service.get_by_id(tenant_id)
    
    if not tenant_config:
        raise NotFoundError(
            code="TENANT_NOT_FOUND",
            message=f"Tenant '{tenant_id}' not found",
        )
    
    return TenantResponse(
        tenant_id=tenant_config.tenant_id,
        name=tenant_config.tenant_name,
        slug=tenant_config.tenant_slug,
        plan=tenant_config.plan,
        is_active=tenant_config.is_active,
        api_keys=None,  # Don't expose keys on GET
        created_at=datetime.now(timezone.utc),  # TODO: Store actual created_at
    )


@router.patch(
    "/tenant/{tenant_id}",
    response_model=TenantResponse,
    summary="Update Tenant",
    description="Update tenant configuration. Requires admin API key.",
)
async def update_tenant(
    request: Request,
    tenant_id: str,
    update_request: UpdateTenantRequest,
    tenant_service: TenantServiceDep,
) -> TenantResponse:
    """Update tenant configuration."""
    require_admin(request)
    
    logger.info("updating_tenant", tenant_id=tenant_id)
    
    # Build update dict from non-None fields
    updates = {}
    if update_request.name is not None:
        updates["tenant_name"] = update_request.name
    if update_request.is_active is not None:
        updates["is_active"] = update_request.is_active
    if update_request.plan is not None:
        updates["plan"] = update_request.plan
    if update_request.config is not None:
        updates.update(update_request.config)
    
    if not updates:
        raise ValidationError(
            code="NO_UPDATES",
            message="No fields to update",
        )
    
    tenant_config = await tenant_service.update_tenant(tenant_id, updates)
    
    if not tenant_config:
        raise NotFoundError(
            code="TENANT_NOT_FOUND",
            message=f"Tenant '{tenant_id}' not found",
        )
    
    return TenantResponse(
        tenant_id=tenant_config.tenant_id,
        name=tenant_config.tenant_name,
        slug=tenant_config.tenant_slug,
        plan=tenant_config.plan,
        is_active=tenant_config.is_active,
        api_keys=None,
        created_at=datetime.now(timezone.utc),
    )


@router.delete(
    "/tenant/{tenant_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Deactivate Tenant",
    description="Deactivate a tenant (soft delete). Requires admin API key.",
)
async def deactivate_tenant(
    request: Request,
    tenant_id: str,
    tenant_service: TenantServiceDep,
) -> None:
    """Deactivate a tenant (soft delete)."""
    require_admin(request)
    
    logger.info("deactivating_tenant", tenant_id=tenant_id)
    
    success = await tenant_service.deactivate_tenant(tenant_id)
    
    if not success:
        raise NotFoundError(
            code="TENANT_NOT_FOUND",
            message=f"Tenant '{tenant_id}' not found",
        )
