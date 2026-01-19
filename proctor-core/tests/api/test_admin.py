"""Tests for admin endpoints."""

import pytest
from httpx import AsyncClient

from app.core.config import settings


# Set admin key for tests
@pytest.fixture(autouse=True)
def setup_admin_key(monkeypatch):
    """Set admin API key for tests."""
    monkeypatch.setattr(settings, "admin_api_key", "pk_admin_development_key_12345")


@pytest.mark.asyncio
async def test_create_tenant_success(client: AsyncClient, admin_headers: dict):
    """Test successful tenant creation."""
    response = await client.post(
        "/v1/admin/tenant",
        headers=admin_headers,
        json={
            "name": "Test Company",
            "slug": "test-company",
            "contact_email": "test@company.com",
            "config": {
                "erp": {
                    "erp_type": "mock",
                    "base_url": "https://erp.test.com",
                },
                "thresholds": {
                    "discrepancy_percentage": 0.05,
                },
            },
            "plan": "pro",
        },
    )
    
    assert response.status_code == 201
    data = response.json()
    
    assert "tenant_id" in data
    assert data["name"] == "Test Company"
    assert data["slug"] == "test-company"
    assert data["plan"] == "pro"
    assert data["is_active"] is True
    assert "api_keys" in data
    assert "live" in data["api_keys"]


@pytest.mark.asyncio
async def test_create_tenant_invalid_slug(client: AsyncClient, admin_headers: dict):
    """Test that invalid slug is rejected."""
    response = await client.post(
        "/v1/admin/tenant",
        headers=admin_headers,
        json={
            "name": "Test Company",
            "slug": "Invalid Slug With Spaces",  # Invalid
            "contact_email": "test@company.com",
            "config": {},
        },
    )
    
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_create_tenant_requires_admin_key(client: AsyncClient, auth_headers: dict):
    """Test that creating tenant requires admin key."""
    response = await client.post(
        "/v1/admin/tenant",
        headers=auth_headers,  # Regular API key
        json={
            "name": "Test",
            "slug": "test",
            "contact_email": "test@test.com",
            "config": {},
        },
    )
    
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_get_tenant_not_found(client: AsyncClient, admin_headers: dict):
    """Test getting non-existent tenant."""
    response = await client.get(
        "/v1/admin/tenant/tnt_nonexistent",
        headers=admin_headers,
    )
    
    assert response.status_code == 404
    data = response.json()
    assert data["error"]["code"] == "TENANT_NOT_FOUND"


@pytest.mark.asyncio
async def test_update_tenant_no_fields(client: AsyncClient, admin_headers: dict):
    """Test that update with no fields fails."""
    response = await client.patch(
        "/v1/admin/tenant/tnt_demo001",
        headers=admin_headers,
        json={},  # No fields to update
    )
    
    assert response.status_code == 422
    data = response.json()
    assert data["error"]["code"] == "NO_UPDATES"
