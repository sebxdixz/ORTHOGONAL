"""Tests for invoice ingestion endpoints."""

import io
import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_ingest_invoice_success(client: AsyncClient, auth_headers: dict):
    """Test successful invoice ingestion."""
    # Create a fake PDF file
    pdf_content = b"%PDF-1.4\ntest invoice content\n%%EOF"
    files = {
        "file": ("invoice.pdf", io.BytesIO(pdf_content), "application/pdf"),
    }
    
    response = await client.post(
        "/v1/ingest/invoice",
        headers=auth_headers,
        files=files,
        data={"po_reference": "PO-2024001"},
    )
    
    assert response.status_code == 200
    data = response.json()
    
    assert "request_id" in data
    assert "trace_id" in data
    assert data["status"] in ["completed", "processing", "pending_approval"]
    assert "result" in data


@pytest.mark.asyncio
async def test_ingest_invoice_invalid_file_type(client: AsyncClient, auth_headers: dict):
    """Test that invalid file type is rejected."""
    # Create a fake ZIP file
    zip_content = b"PK\x03\x04fake zip content"
    files = {
        "file": ("archive.zip", io.BytesIO(zip_content), "application/zip"),
    }
    
    response = await client.post(
        "/v1/ingest/invoice",
        headers=auth_headers,
        files=files,
    )
    
    assert response.status_code == 422
    data = response.json()
    assert data["error"]["code"] == "INVALID_FILE_TYPE"


@pytest.mark.asyncio
async def test_ingest_invoice_with_metadata(client: AsyncClient, auth_headers: dict):
    """Test invoice ingestion with metadata."""
    pdf_content = b"%PDF-1.4\ntest\n%%EOF"
    files = {
        "file": ("invoice.pdf", io.BytesIO(pdf_content), "application/pdf"),
    }
    
    response = await client.post(
        "/v1/ingest/invoice",
        headers=auth_headers,
        files=files,
        data={
            "po_reference": "PO-2024001",
            "metadata": '{"department": "purchasing"}',
            "priority": "high",
        },
    )
    
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_ingest_invoice_invalid_metadata_json(client: AsyncClient, auth_headers: dict):
    """Test that invalid metadata JSON is rejected."""
    pdf_content = b"%PDF-1.4\ntest\n%%EOF"
    files = {
        "file": ("invoice.pdf", io.BytesIO(pdf_content), "application/pdf"),
    }
    
    response = await client.post(
        "/v1/ingest/invoice",
        headers=auth_headers,
        files=files,
        data={"metadata": "not valid json"},
    )
    
    assert response.status_code == 422
    data = response.json()
    assert data["error"]["code"] == "INVALID_METADATA"


@pytest.mark.asyncio
async def test_get_invoice_status_not_found(client: AsyncClient, auth_headers: dict):
    """Test getting status for non-existent trace."""
    response = await client.get(
        "/v1/ingest/invoice/trc_nonexistent_12345/status",
        headers=auth_headers,
    )
    
    assert response.status_code == 404
    data = response.json()
    assert data["error"]["code"] == "TRACE_NOT_FOUND"


@pytest.mark.asyncio
async def test_submit_decision_requires_reason_for_reject(
    client: AsyncClient, 
    auth_headers: dict
):
    """Test that reject decision requires reason."""
    response = await client.post(
        "/v1/ingest/invoice/trc_test_12345/decision",
        headers=auth_headers,
        json={
            "decision": "reject",
            # Missing reason
        },
    )
    
    assert response.status_code == 422
    data = response.json()
    assert data["error"]["code"] == "REASON_REQUIRED"
