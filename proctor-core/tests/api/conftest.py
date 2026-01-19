"""Pytest fixtures for API tests."""

import pytest
from httpx import AsyncClient, ASGITransport

from app.main import app
from app.services.tenant import TenantService


# Test API keys
TEST_API_KEY_VALID = "pk_live_demo_tenant_key_12345"
TEST_API_KEY_INVALID = "pk_live_invalid_key_00000"
TEST_API_KEY_ADMIN = "pk_admin_development_key_12345"


@pytest.fixture
def anyio_backend():
    """Use asyncio backend."""
    return "asyncio"


@pytest.fixture
async def client():
    """Create async test client."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest.fixture
def valid_api_key():
    """Return valid test API key."""
    return TEST_API_KEY_VALID


@pytest.fixture
def invalid_api_key():
    """Return invalid API key."""
    return TEST_API_KEY_INVALID


@pytest.fixture
def admin_api_key():
    """Return admin API key."""
    return TEST_API_KEY_ADMIN


@pytest.fixture
def auth_headers(valid_api_key):
    """Return headers with valid API key."""
    return {"X-API-Key": valid_api_key}


@pytest.fixture
def admin_headers(admin_api_key):
    """Return headers with admin API key."""
    return {"X-API-Key": admin_api_key}


@pytest.fixture
def sample_pdf_content():
    """Return sample PDF-like content for testing."""
    # Minimal PDF header (not a real PDF, but enough for content-type validation)
    return b"%PDF-1.4\n%test content\n%%EOF"


@pytest.fixture
def tenant_service():
    """Return tenant service instance."""
    return TenantService()
