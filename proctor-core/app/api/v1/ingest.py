"""Invoice ingestion endpoints."""

from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, File, Form, UploadFile, HTTPException, status
import structlog

from app.api.deps import TenantDep, ProctorServiceDep
from app.core.config import settings
from app.core.exceptions import ValidationError, NotFoundError, ProcessingError
from app.core.security import generate_request_id
from app.models.requests import HumanDecisionRequest
from app.models.responses import IngestResponse, DecisionResponse


router = APIRouter()
logger = structlog.get_logger(__name__)


@router.post(
    "/invoice",
    response_model=IngestResponse,
    summary="Ingest Invoice",
    description="Upload and process an invoice document (PDF or image).",
    status_code=status.HTTP_200_OK,
)
async def ingest_invoice(
    tenant: TenantDep,
    proctor_service: ProctorServiceDep,
    file: Annotated[UploadFile, File(description="Invoice document (PDF, PNG, JPG, WEBP)")],
    po_reference: Annotated[str | None, Form(description="Optional PO reference")] = None,
    metadata: Annotated[str | None, Form(description="JSON metadata string")] = None,
    callback_url: Annotated[str | None, Form(description="Webhook callback URL")] = None,
    priority: Annotated[str, Form(description="Processing priority")] = "normal",
) -> IngestResponse:
    """
    Process an invoice document through the PROCTOR agent.
    
    The document will be:
    1. Validated for file type and size
    2. Processed through OCR to extract data
    3. Compared against the Purchase Order
    4. Analyzed for discrepancies
    5. Auto-approved or flagged for human review
    
    Returns the processing result or a trace_id for async polling.
    """
    request_id = generate_request_id()
    
    logger.info(
        "ingest_request_received",
        request_id=request_id,
        tenant_id=tenant.tenant_id,
        file_name=file.filename,
        content_type=file.content_type,
    )
    
    # Validate file type
    if file.content_type not in settings.allowed_file_types:
        raise ValidationError(
            code="INVALID_FILE_TYPE",
            message=f"File type '{file.content_type}' is not supported",
            details={
                "supported_types": settings.allowed_file_types,
                "received_type": file.content_type,
            },
        )
    
    # Read file content
    file_content = await file.read()
    
    # Validate file size
    if len(file_content) > settings.max_upload_size_bytes:
        raise ValidationError(
            code="FILE_TOO_LARGE",
            message=f"File exceeds maximum size of {settings.max_upload_size_mb}MB",
            details={
                "max_size_mb": settings.max_upload_size_mb,
                "received_size_mb": round(len(file_content) / (1024 * 1024), 2),
            },
        )
    
    # Parse metadata if provided
    parsed_metadata = None
    if metadata:
        try:
            import json
            parsed_metadata = json.loads(metadata)
        except json.JSONDecodeError:
            raise ValidationError(
                code="INVALID_METADATA",
                message="Metadata must be valid JSON",
            )
    
    try:
        # Process through PROCTOR
        trace_id, result = await proctor_service.process_invoice(
            file_content=file_content,
            file_name=file.filename or "unknown.pdf",
            file_type=file.content_type or "application/pdf",
            tenant_config=tenant,
            po_reference=po_reference,
            metadata=parsed_metadata,
        )
        
        # Determine response status
        if result.decision == "human_review_required":
            response_status = "pending_approval"
        elif result.decision in ["auto_approved", "human_approved"]:
            response_status = "completed"
        else:
            response_status = "completed"
        
        return IngestResponse(
            request_id=request_id,
            trace_id=trace_id,
            status=response_status,
            result=result,
            created_at=datetime.now(timezone.utc),
        )
        
    except Exception as e:
        logger.exception("ingest_processing_failed", request_id=request_id)
        raise ProcessingError(
            code="PROCESSING_FAILED",
            message="Failed to process invoice",
            details={"error": str(e)},
        )


@router.get(
    "/invoice/{trace_id}/status",
    response_model=IngestResponse,
    summary="Get Processing Status",
    description="Get the status of a processing job by trace ID.",
)
async def get_invoice_status(
    trace_id: str,
    tenant: TenantDep,
    proctor_service: ProctorServiceDep,
) -> IngestResponse:
    """
    Get the status of a previously submitted invoice.
    
    Use this endpoint to poll for async processing results.
    """
    stored = await proctor_service.get_processing_status(
        trace_id=trace_id,
        tenant_id=tenant.tenant_id,
    )
    
    if not stored:
        raise NotFoundError(
            code="TRACE_NOT_FOUND",
            message=f"Processing trace '{trace_id}' not found",
        )
    
    state = stored.get("state", {})
    result = proctor_service._build_result(state)
    
    # Determine status
    if stored.get("decision"):
        response_status = "completed"
    elif result.decision == "human_review_required":
        response_status = "pending_approval"
    else:
        response_status = "completed"
    
    return IngestResponse(
        request_id=generate_request_id(),
        trace_id=trace_id,
        status=response_status,
        result=result,
        created_at=datetime.fromisoformat(stored.get("created_at", datetime.now(timezone.utc).isoformat())),
    )


@router.post(
    "/invoice/{trace_id}/decision",
    response_model=DecisionResponse,
    summary="Submit Human Decision",
    description="Submit a human decision for an invoice pending approval.",
)
async def submit_decision(
    trace_id: str,
    decision_request: HumanDecisionRequest,
    tenant: TenantDep,
    proctor_service: ProctorServiceDep,
) -> DecisionResponse:
    """
    Submit a human decision for a pending invoice.
    
    Decisions:
    - **approve**: Accept the invoice despite discrepancies
    - **reject**: Reject the invoice
    - **claim**: Send a claim to the vendor
    """
    logger.info(
        "decision_received",
        trace_id=trace_id,
        decision=decision_request.decision,
        tenant_id=tenant.tenant_id,
    )
    
    # Validate reason for reject/claim
    if decision_request.decision in ["reject", "claim"] and not decision_request.reason:
        raise ValidationError(
            code="REASON_REQUIRED",
            message="Reason is required for reject/claim decisions",
        )
    
    result = await proctor_service.submit_decision(
        trace_id=trace_id,
        tenant_id=tenant.tenant_id,
        decision=decision_request.decision,
        reason=decision_request.reason,
        approved_by=decision_request.approved_by,
    )
    
    if result is None:
        raise NotFoundError(
            code="TRACE_NOT_FOUND",
            message=f"Processing trace '{trace_id}' not found or unauthorized",
        )
    
    return DecisionResponse(
        trace_id=trace_id,
        status="completed",
        final_action=result.decision,
        decision_recorded_at=datetime.now(timezone.utc),
    )
