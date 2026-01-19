"""Monthly close background tasks."""

import asyncio
from datetime import datetime, timedelta
from typing import Any

import structlog

from app.core.celery import celery_app
from app.services.tenant import TenantService
from app.services.closer.reporter import MonthlyReporter


logger = structlog.get_logger(__name__)


@celery_app.task(
    bind=True,
    name='app.tasks.monthly_close.generate_monthly_close',
    max_retries=3,
    default_retry_delay=300,  # 5 minutes
)
def generate_monthly_close(
    self,
    tenant_id: str,
    year: int | None = None,
    month: int | None = None,
    send_email: bool = True,
) -> dict[str, Any]:
    """
    Generate monthly close report for a single tenant.
    
    Args:
        tenant_id: Tenant ID to generate report for
        year: Report year (defaults to previous month)
        month: Report month (defaults to previous month)
        send_email: Whether to send email notifications
        
    Returns:
        Dict with report results
    """
    logger.info(
        "monthly_close_task_started",
        task_id=self.request.id,
        tenant_id=tenant_id,
        year=year,
        month=month,
    )
    
    try:
        # Calculate previous month if not specified
        if year is None or month is None:
            today = datetime.now()
            first_of_month = today.replace(day=1)
            last_month = first_of_month - timedelta(days=1)
            year = year or last_month.year
            month = month or last_month.month
        
        # Run async code
        result = asyncio.run(
            _generate_report_async(tenant_id, year, month, send_email)
        )
        
        logger.info(
            "monthly_close_task_completed",
            task_id=self.request.id,
            tenant_id=tenant_id,
            total_cases=result.get("total_cases"),
        )
        
        return result
        
    except Exception as e:
        logger.exception(
            "monthly_close_task_failed",
            task_id=self.request.id,
            tenant_id=tenant_id,
            error=str(e),
        )
        
        # Retry on failure
        raise self.retry(exc=e)


@celery_app.task(
    bind=True,
    name='app.tasks.monthly_close.generate_monthly_close_all',
    max_retries=1,
)
def generate_monthly_close_all(self) -> dict[str, Any]:
    """
    Generate monthly close reports for ALL active tenants.
    
    This is the scheduled task that runs on the 1st of each month.
    
    Returns:
        Summary of all report generations
    """
    logger.info(
        "monthly_close_all_started",
        task_id=self.request.id,
    )
    
    try:
        results = asyncio.run(_generate_all_reports_async())
        
        success_count = sum(1 for r in results if r.get("status") == "success")
        error_count = sum(1 for r in results if r.get("status") == "error")
        
        logger.info(
            "monthly_close_all_completed",
            task_id=self.request.id,
            total_tenants=len(results),
            success=success_count,
            errors=error_count,
        )
        
        return {
            "total_tenants": len(results),
            "success": success_count,
            "errors": error_count,
            "results": results,
        }
        
    except Exception as e:
        logger.exception(
            "monthly_close_all_failed",
            task_id=self.request.id,
            error=str(e),
        )
        raise


async def _generate_report_async(
    tenant_id: str,
    year: int,
    month: int,
    send_email: bool,
) -> dict[str, Any]:
    """Async helper to generate report."""
    tenant_service = TenantService()
    
    # Get tenant config
    tenant = await tenant_service.get_by_id(tenant_id)
    if not tenant:
        raise ValueError(f"Tenant {tenant_id} not found")
    
    # Generate report
    reporter = MonthlyReporter(tenant_config=tenant)
    result = await reporter.generate_monthly_close(
        year=year,
        month=month,
        send_email=send_email,
    )
    
    return {
        "status": "success",
        "tenant_id": tenant_id,
        "year": year,
        "month": month,
        "total_cases": result.total_cases,
        "total_amount": result.total_amount,
        "pdf_url": result.pdf_url,
        "excel_url": result.excel_url,
        "pdf_hash": result.pdf_hash,
        "data_hash": result.data_hash,
        "generation_time_ms": result.generation_time_ms,
        "emails_sent_to": result.emails_sent_to,
    }


async def _generate_all_reports_async() -> list[dict[str, Any]]:
    """Async helper to generate all reports."""
    tenant_service = TenantService()
    
    # Calculate previous month
    today = datetime.now()
    first_of_month = today.replace(day=1)
    last_month = first_of_month - timedelta(days=1)
    year = last_month.year
    month = last_month.month
    
    # Get all active tenants
    tenants = await tenant_service.get_all_active()
    
    results = []
    for tenant in tenants:
        try:
            result = await _generate_report_async(
                tenant_id=tenant.tenant_id,
                year=year,
                month=month,
                send_email=True,
            )
            results.append(result)
            
        except Exception as e:
            logger.exception(
                "tenant_report_failed",
                tenant_id=tenant.tenant_id,
                error=str(e),
            )
            results.append({
                "status": "error",
                "tenant_id": tenant.tenant_id,
                "year": year,
                "month": month,
                "error": str(e),
            })
    
    return results
