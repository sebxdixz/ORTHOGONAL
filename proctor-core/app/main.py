"""FastAPI application factory."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import ValidationError as PydanticValidationError
import structlog

from app.core.config import settings
from app.core.exceptions import (
    APIError,
    api_exception_handler,
    validation_exception_handler,
    generic_exception_handler,
)
from app.middleware.logging import RequestLoggingMiddleware
from app.middleware.tenant import TenantMiddleware
from app.services.tenant import TenantService
from app.api.v1 import router as v1_router


# Configure structlog
def setup_logging() -> None:
    """Configure structured logging."""
    processors = [
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
    ]
    
    if settings.log_format == "json":
        processors.append(structlog.processors.JSONRenderer())
    else:
        processors.append(structlog.dev.ConsoleRenderer(colors=True))
    
    structlog.configure(
        processors=processors,
        wrapper_class=structlog.make_filtering_bound_logger(
            structlog.stdlib.logging.getLevelName(settings.log_level)
        ),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )


logger = structlog.get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler."""
    # Startup
    logger.info(
        "application_starting",
        app_name=settings.app_name,
        version=settings.app_version,
        env=settings.env,
    )
    
    # Initialize services
    # TODO: Initialize database connection pool
    # TODO: Initialize Redis connection
    
    yield
    
    # Shutdown
    logger.info("application_shutting_down")
    # TODO: Close database connections
    # TODO: Close Redis connections


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    
    setup_logging()
    
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description="""
## PROCTOR API

Multi-tenant API Gateway for the PROCTOR autonomous logistics agent.

### Features
- Invoice ingestion and processing
- Automatic discrepancy detection
- Human-in-the-loop approval workflow
- Multi-tenant with per-client configuration

### Authentication
All endpoints (except `/v1/health`) require an API key via the `X-API-Key` header.
        """,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )
    
    # === CORS ===
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=settings.cors_allow_credentials,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    
    # === Custom Middleware (order matters - first added = last executed) ===
    
    # Tenant resolution middleware
    tenant_service = TenantService()
    app.add_middleware(TenantMiddleware, tenant_service=tenant_service)
    
    # Request logging middleware (should be outermost)
    app.add_middleware(RequestLoggingMiddleware)
    
    # === Exception Handlers ===
    app.add_exception_handler(APIError, api_exception_handler)
    app.add_exception_handler(PydanticValidationError, validation_exception_handler)
    app.add_exception_handler(Exception, generic_exception_handler)
    
    # === Routes ===
    app.include_router(v1_router)
    
    return app


# Create the app instance
app = create_app()


if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(
        "app.main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.is_development,
        log_level=settings.log_level.lower(),
    )
