"""Tenant resolution middleware."""

from contextvars import ContextVar
from typing import Callable

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
import structlog

from app.core.config import settings
from app.core.exceptions import AuthenticationError, AuthorizationError
from app.models.tenant import TenantConfig


logger = structlog.get_logger(__name__)

# Context variable for current tenant
current_tenant_var: ContextVar[TenantConfig | None] = ContextVar(
    "current_tenant",
    default=None
)


def get_current_tenant() -> TenantConfig | None:
    """Get the current tenant from context."""
    return current_tenant_var.get()


class TenantMiddleware(BaseHTTPMiddleware):
    """
    Middleware that resolves tenant by API key.
    
    - Extracts X-API-Key from headers
    - Looks up tenant in database
    - Injects TenantConfig into request context
    """
    
    # Routes that don't require authentication
    PUBLIC_ROUTES = {
        "/v1/health",
        "/docs",
        "/redoc",
        "/openapi.json",
        "/",
    }
    
    def __init__(self, app, tenant_service=None):
        """
        Initialize middleware.
        
        Args:
            app: FastAPI application
            tenant_service: TenantService instance (injected)
        """
        super().__init__(app)
        self.tenant_service = tenant_service

    async def dispatch(
        self, request: Request, call_next: Callable
    ) -> Response:
        # Skip auth for public routes
        path = request.url.path.rstrip("/")
        if path in self.PUBLIC_ROUTES or path.startswith("/docs"):
            return await call_next(request)
        
        # Extract API Key
        api_key = request.headers.get(settings.api_key_header)
        
        if not api_key:
            logger.warning("missing_api_key", path=path)
            raise AuthenticationError(
                code="MISSING_API_KEY",
                message=f"Header '{settings.api_key_header}' is required",
            )
        
        # Check if admin endpoint
        is_admin_route = path.startswith("/v1/admin")
        
        if is_admin_route:
            # Admin routes use a special admin key
            if not self._verify_admin_key(api_key):
                logger.warning("invalid_admin_key", path=path)
                raise AuthorizationError(
                    code="INSUFFICIENT_PERMISSIONS",
                    message="Admin API key required for this endpoint",
                )
            # Admin requests don't have a tenant context
            request.state.tenant = None
            request.state.is_admin = True
            return await call_next(request)
        
        # Resolve tenant from API key
        if not self.tenant_service:
            # Fallback for testing without service
            logger.warning("tenant_service_not_configured")
            request.state.tenant = None
            return await call_next(request)
        
        tenant = await self.tenant_service.get_by_api_key(api_key)
        
        if not tenant:
            logger.warning("invalid_api_key", path=path)
            raise AuthenticationError(
                code="INVALID_API_KEY",
                message="API key not found or invalid",
            )
        
        if not tenant.is_active:
            logger.warning(
                "tenant_disabled",
                tenant_id=tenant.tenant_id,
                path=path,
            )
            raise AuthorizationError(
                code="API_KEY_DISABLED",
                message="This API key has been disabled",
            )
        
        # Bind tenant to context
        token = current_tenant_var.set(tenant)
        
        # Add to request state for easy access in handlers
        request.state.tenant = tenant
        request.state.is_admin = False
        
        # Bind tenant info to logs
        structlog.contextvars.bind_contextvars(
            tenant_id=tenant.tenant_id,
            tenant_name=tenant.tenant_name,
        )
        
        logger.info("tenant_resolved", plan=tenant.plan)
        
        try:
            response = await call_next(request)
            return response
        finally:
            current_tenant_var.reset(token)
    
    def _verify_admin_key(self, api_key: str) -> bool:
        """Verify if the API key is a valid admin key."""
        if not settings.admin_api_key:
            # No admin key configured, deny all
            return False
        
        # Timing-safe comparison
        import hmac
        return hmac.compare_digest(api_key, settings.admin_api_key)
