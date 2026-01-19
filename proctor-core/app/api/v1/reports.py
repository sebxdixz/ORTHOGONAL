"""Report generation API endpoints."""

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, BackgroundTasks
from pydantic import BaseModel, Field

from app.api.deps import get_current_tenant, get_admin_key
from app.models.tenant import TenantConfig
from app.services.closer.reporter import MonthlyReporter
from app.core.exceptions import NotFoundError, ValidationError


router = APIRouter(prefix="/reports", tags=["Reports"])


class GenerateReportRequest(BaseModel):
    """Request to generate a report."""
    
    tenant_id: str | None = Field(
        None,
        description="Tenant ID (admin only, defaults to current tenant)"
    )
    year: int = Field(
        ...,
        ge=2020,
        le=2100,
        description="Report year"
    )
    month: int = Field(
        ...,
        ge=1,
        le=12,
        description="Report month (1-12)"
    )
    send_email: bool = Field(
        False,
        description="Send report via email"
    )
    async_mode: bool = Field(
        False,
        description="Generate in background (returns task ID)"
    )


class ReportResponse(BaseModel):
    """Response with generated report info."""
    
    status: str
    tenant_id: str
    year: int
    month: int
    total_cases: int
    total_amount: float
    pdf_url: str | None
    excel_url: str | None
    data_hash: str
    generation_time_ms: int


class TaskResponse(BaseModel):
    """Response when report is queued."""
    
    status: str = "queued"
    task_id: str
    message: str


@router.post(
    "/generate",
    response_model=ReportResponse | TaskResponse,
    summary="Generate monthly report",
    description="Generate a monthly reconciliation report for the tenant.",
)
async def generate_report(
    request: GenerateReportRequest,
    background_tasks: BackgroundTasks,
    tenant: TenantConfig = Depends(get_current_tenant),
):
    """
    Generate a monthly reconciliation report.
    
    - **year**: Report year
    - **month**: Report month (1-12)
    - **send_email**: Send report to distribution list
    - **async_mode**: Generate in background
    """
    # Validate date is not in the future
    now = datetime.now()
    if request.year > now.year or (request.year == now.year and request.month > now.month):
        raise ValidationError(
            message="Cannot generate report for future periods",
            details={"year": request.year, "month": request.month},
        )
    
    # Use provided tenant_id only if admin
    target_tenant = tenant
    
    if request.async_mode:
        # Queue background task
        from app.tasks.monthly_close import generate_monthly_close
        
        task = generate_monthly_close.delay(
            tenant_id=target_tenant.tenant_id,
            year=request.year,
            month=request.month,
            send_email=request.send_email,
        )
        
        return TaskResponse(
            status="queued",
            task_id=task.id,
            message=f"Report generation queued. Task ID: {task.id}",
        )
    
    # Generate synchronously
    reporter = MonthlyReporter(tenant_config=target_tenant)
    
    result = await reporter.generate_monthly_close(
        year=request.year,
        month=request.month,
        send_email=request.send_email,
    )
    
    return ReportResponse(
        status="completed",
        tenant_id=result.tenant_id,
        year=result.report_year,
        month=result.report_month,
        total_cases=result.total_cases,
        total_amount=result.total_amount,
        pdf_url=result.pdf_url,
        excel_url=result.excel_url,
        data_hash=result.data_hash,
        generation_time_ms=result.generation_time_ms,
    )


@router.get(
    "/task/{task_id}",
    summary="Get task status",
    description="Check the status of a background report generation task.",
)
async def get_task_status(
    task_id: str,
    tenant: TenantConfig = Depends(get_current_tenant),
):
    """Get status of a background task."""
    from app.core.celery import celery_app
    
    result = celery_app.AsyncResult(task_id)
    
    response = {
        "task_id": task_id,
        "status": result.status,
    }
    
    if result.ready():
        if result.successful():
            response["result"] = result.result
        else:
            response["error"] = str(result.result)
    
    return response


@router.get(
    "/history",
    summary="Get report history",
    description="Get list of previously generated reports.",
)
async def get_report_history(
    tenant: TenantConfig = Depends(get_current_tenant),
    year: int | None = Query(None, description="Filter by year"),
    limit: int = Query(20, ge=1, le=100),
):
    """
    Get report generation history for the tenant.
    
    TODO: Implement actual query from monthly_reports table.
    """
    # Placeholder - would query monthly_reports table
    return {
        "tenant_id": tenant.tenant_id,
        "reports": [],
        "total": 0,
        "message": "Report history not yet implemented",
    }
