"""Tests for health endpoints."""

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_health_check_returns_200(client: AsyncClient):
    """Test that health endpoint returns 200 OK."""
    response = await client.get("/v1/health")
    
    assert response.status_code == 200
    data = response.json()
    
    assert data["status"] in ["healthy", "unhealthy", "degraded"]
    assert "version" in data
    assert "timestamp" in data
    assert "checks" in data


@pytest.mark.asyncio
async def test_health_check_no_auth_required(client: AsyncClient):
    """Test that health endpoint doesn't require authentication."""
    # No X-API-Key header
    response = await client.get("/v1/health")
    
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_root_endpoint(client: AsyncClient):
    """Test root endpoint returns API info."""
    response = await client.get("/v1/")
    
    assert response.status_code == 200
    data = response.json()
    
    assert "name" in data
    assert "version" in data
