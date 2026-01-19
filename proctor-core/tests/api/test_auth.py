"""Tests for authentication middleware."""

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_missing_api_key_returns_401(client: AsyncClient):
    """Test that missing API key returns 401."""
    response = await client.post("/v1/ingest/invoice")
    
    assert response.status_code == 401
    data = response.json()
    
    assert data["error"]["code"] == "MISSING_API_KEY"


@pytest.mark.asyncio
async def test_invalid_api_key_returns_401(client: AsyncClient, invalid_api_key: str):
    """Test that invalid API key returns 401."""
    response = await client.post(
        "/v1/ingest/invoice",
        headers={"X-API-Key": invalid_api_key},
    )
    
    assert response.status_code == 401
    data = response.json()
    
    assert data["error"]["code"] == "INVALID_API_KEY"


@pytest.mark.asyncio
async def test_valid_api_key_passes_auth(client: AsyncClient, auth_headers: dict):
    """Test that valid API key passes authentication."""
    # Will fail with 422 (validation) not 401 (auth)
    response = await client.post(
        "/v1/ingest/invoice",
        headers=auth_headers,
    )
    
    # Should NOT be 401 - auth passed, but request is incomplete
    assert response.status_code != 401


@pytest.mark.asyncio
async def test_admin_endpoint_requires_admin_key(client: AsyncClient, auth_headers: dict):
    """Test that admin endpoints require admin API key."""
    # Regular API key should fail
    response = await client.post(
        "/v1/admin/tenant",
        headers=auth_headers,
        json={"name": "Test", "slug": "test", "contact_email": "test@test.com", "config": {}},
    )
    
    assert response.status_code == 403
    data = response.json()
    assert data["error"]["code"] == "INSUFFICIENT_PERMISSIONS"
