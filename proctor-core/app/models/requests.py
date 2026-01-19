"""Request DTOs for API endpoints."""

from typing import Literal

from pydantic import BaseModel, Field, HttpUrl, EmailStr


class IngestInvoiceRequest(BaseModel):
    """Request body for invoice ingestion (metadata part)."""
    
    po_reference: str | None = Field(
        default=None,
        description="Manual PO reference if not in document"
    )
    
    metadata: dict[str, str] | None = Field(
        default=None,
        description="Additional metadata from client"
    )
    
    callback_url: HttpUrl | None = Field(
        default=None,
        description="Webhook URL for async notification"
    )
    
    priority: Literal["low", "normal", "high"] = Field(
        default="normal",
        description="Processing priority"
    )


class HumanDecisionRequest(BaseModel):
    """Request for human decision on pending invoice."""
    
    decision: Literal["approve", "reject", "claim"] = Field(
        ...,
        description="Decision taken"
    )
    
    reason: str | None = Field(
        default=None,
        max_length=1000,
        description="Justification (required for reject/claim)"
    )
    
    approved_by: str | None = Field(
        default=None,
        description="Identifier of the approver"
    )


class CreateTenantRequest(BaseModel):
    """Request to create a new tenant."""
    
    name: str = Field(..., min_length=2, max_length=255)
    slug: str = Field(..., min_length=2, max_length=100, pattern=r"^[a-z0-9-]+$")
    contact_email: EmailStr
    
    config: dict = Field(
        ...,
        description="Tenant configuration (ERP, thresholds, notifications)"
    )
    
    plan: Literal["free", "pro", "enterprise"] = "pro"


class UpdateTenantRequest(BaseModel):
    """Request to update a tenant."""
    
    name: str | None = Field(default=None, min_length=2, max_length=255)
    contact_email: EmailStr | None = None
    config: dict | None = None
    is_active: bool | None = None
    plan: Literal["free", "pro", "enterprise"] | None = None
