"""Response DTOs for API endpoints."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class ErrorDetail(BaseModel):
    """Error detail structure."""
    
    code: str
    message: str
    details: dict[str, Any] | None = None


class ErrorResponse(BaseModel):
    """Standard error response."""
    
    error: ErrorDetail


class HealthCheck(BaseModel):
    """Individual health check result."""
    
    status: Literal["ok", "error", "degraded"]
    latency_ms: float | None = None
    error: str | None = None


class HealthResponse(BaseModel):
    """Health check response."""
    
    status: Literal["healthy", "unhealthy", "degraded"]
    version: str
    timestamp: datetime
    checks: dict[str, Literal["ok", "error", "degraded"]]
    error: str | None = None


class InvoiceSummary(BaseModel):
    """Summary of extracted invoice."""
    
    invoice_number: str
    vendor_name: str
    total: str
    currency: str
    line_items_count: int | None = None


class PurchaseOrderSummary(BaseModel):
    """Summary of matched PO."""
    
    po_number: str
    matched: bool
    total: str


class DiscrepancySummary(BaseModel):
    """Summary of a discrepancy."""
    
    type: str
    severity: str
    field: str
    expected: str
    actual: str
    difference: str | None = None


class ProcessingResult(BaseModel):
    """Result of invoice processing."""
    
    decision: Literal[
        "auto_approved",
        "human_approved",
        "human_review_required",
        "rejected",
        "claim_sent",
        "info_required",
    ]
    confidence_score: float
    invoice: InvoiceSummary | None = None
    purchase_order: PurchaseOrderSummary | None = None
    discrepancies: list[DiscrepancySummary] = Field(default_factory=list)
    processing_time_ms: int | None = None
    approval_url: str | None = None
    expires_at: datetime | None = None


class IngestResponse(BaseModel):
    """Response for invoice ingestion."""
    
    request_id: str
    trace_id: str
    status: Literal["completed", "processing", "pending_approval", "failed"]
    result: ProcessingResult | None = None
    message: str | None = None
    callback_url: str | None = None
    status_url: str | None = None
    created_at: datetime


class TenantAPIKeys(BaseModel):
    """API keys for a tenant."""
    
    live: str
    test: str | None = None


class TenantResponse(BaseModel):
    """Response for tenant operations."""
    
    tenant_id: str
    name: str
    slug: str
    plan: str
    is_active: bool
    api_keys: TenantAPIKeys | None = None
    created_at: datetime


class DecisionResponse(BaseModel):
    """Response for human decision."""
    
    trace_id: str
    status: Literal["completed", "failed"]
    final_action: str | None = None
    decision_recorded_at: datetime
