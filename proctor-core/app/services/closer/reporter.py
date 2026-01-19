"""Monthly Reporter - Orchestrates report generation and distribution."""

import time
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

import structlog

from app.models.tenant import TenantConfig
from app.services.closer.aggregator import DataAggregator
from app.services.closer.excel import ExcelGenerator
from app.services.closer.pdf import PDFGenerator
from app.services.storage.factory import StorageFactory


logger = structlog.get_logger(__name__)


@dataclass
class ReportResult:
    """Result of report generation."""
    
    tenant_id: str
    report_year: int
    report_month: int
    
    # Generated files
    pdf_path: Path | None
    pdf_url: str | None
    pdf_hash: str
    
    excel_path: Path | None
    excel_url: str | None
    excel_hash: str
    
    data_hash: str
    
    # Metrics
    total_cases: int
    total_amount: float
    generation_time_ms: int
    
    # Distribution
    emails_sent_to: list[str]
    distribution_status: str


class MonthlyReporter:
    """
    Orchestrates monthly report generation.
    
    Flow:
    1. Aggregate data from DB
    2. Generate Excel report
    3. Generate PDF report
    4. Upload to storage
    5. Send email notifications
    """
    
    def __init__(
        self,
        tenant_config: TenantConfig,
        aggregator: DataAggregator | None = None,
        excel_generator: ExcelGenerator | None = None,
        pdf_generator: PDFGenerator | None = None,
        storage_service=None,
    ):
        """
        Initialize reporter.
        
        Args:
            tenant_config: Tenant configuration
            aggregator: Data aggregator (created if not provided)
            excel_generator: Excel generator (created if not provided)
            pdf_generator: PDF generator (created if not provided)
            storage_service: Storage service (created if not provided)
        """
        self.tenant = tenant_config
        self.aggregator = aggregator or DataAggregator()
        self.excel_gen = excel_generator or ExcelGenerator()
        self.pdf_gen = pdf_generator or PDFGenerator()
        self.storage = storage_service or StorageFactory.get_default()
        self.logger = structlog.get_logger(__name__)
    
    async def generate_monthly_close(
        self,
        year: int,
        month: int,
        output_dir: Path | str | None = None,
        send_email: bool = True,
    ) -> ReportResult:
        """
        Generate complete monthly close report.
        
        Args:
            year: Report year
            month: Report month (1-12)
            output_dir: Directory for generated files
            send_email: Whether to send email notifications
            
        Returns:
            ReportResult with all generated artifacts
        """
        start_time = time.perf_counter()
        
        self.logger.info(
            "monthly_close_started",
            tenant_id=self.tenant.tenant_id,
            year=year,
            month=month,
        )
        
        # Setup output directory
        if output_dir is None:
            output_dir = Path("./reports")
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        
        # Format period string
        month_names = [
            "", "January", "February", "March", "April", "May", "June",
            "July", "August", "September", "October", "November", "December"
        ]
        report_period = f"{month_names[month]} {year}"
        
        try:
            # 1. Aggregate data
            self.logger.info("aggregating_data")
            
            cases = await self.aggregator.get_cases_data(
                tenant_id=self.tenant.tenant_id,
                year=year,
                month=month,
            )
            
            vendors = await self.aggregator.get_vendor_summary(
                tenant_id=self.tenant.tenant_id,
                year=year,
                month=month,
            )
            
            kpis = await self.aggregator.get_kpis(
                tenant_id=self.tenant.tenant_id,
                year=year,
                month=month,
            )
            
            discrepancy_analysis = await self.aggregator.get_discrepancy_analysis(
                tenant_id=self.tenant.tenant_id,
                year=year,
                month=month,
            )
            
            # 2. Generate Excel
            self.logger.info("generating_excel")
            
            excel_filename = f"PROCTOR_Report_{self.tenant.tenant_slug}_{year}_{month:02d}.xlsx"
            excel_path = output_dir / excel_filename
            
            # Calculate data hash first (same for both reports)
            from app.services.closer.pdf import calculate_integrity_hash
            data_hash = calculate_integrity_hash(kpis, vendors)
            
            self.excel_gen.generate(
                cases=cases,
                vendors=vendors,
                kpis=kpis,
                discrepancy_analysis=discrepancy_analysis,
                document_urls=None,  # TODO: Fetch document URLs
                output_path=excel_path,
                agent_version="1.0.0",
                tenant_name=self.tenant.tenant_name,
                report_period=report_period,
                data_hash=data_hash,
            )
            
            # Calculate Excel hash
            import hashlib
            with open(excel_path, 'rb') as f:
                excel_hash = hashlib.sha256(f.read()).hexdigest()
            
            # 3. Generate PDF
            self.logger.info("generating_pdf")
            
            pdf_filename = f"PROCTOR_Report_{self.tenant.tenant_slug}_{year}_{month:02d}.pdf"
            pdf_path = output_dir / pdf_filename
            
            _, _, pdf_hash = self.pdf_gen.generate(
                kpis=kpis,
                vendors=vendors,
                discrepancy_analysis=discrepancy_analysis,
                tenant_name=self.tenant.tenant_name,
                report_period=report_period,
                output_path=pdf_path,
            )
            
            # 4. Upload to storage
            self.logger.info("uploading_to_storage")
            
            pdf_url = None
            excel_url = None
            
            try:
                # Upload PDF
                pdf_storage_path = self.storage.build_report_path(
                    tenant_slug=self.tenant.tenant_slug,
                    year=year,
                    month=month,
                    filename=pdf_filename,
                )
                pdf_result = await self.storage.upload(
                    content=pdf_path.read_bytes(),
                    path=pdf_storage_path,
                    mime_type="application/pdf",
                )
                pdf_url = pdf_result.storage_url
                
                # Upload Excel
                excel_storage_path = self.storage.build_report_path(
                    tenant_slug=self.tenant.tenant_slug,
                    year=year,
                    month=month,
                    filename=excel_filename,
                )
                excel_result = await self.storage.upload(
                    content=excel_path.read_bytes(),
                    path=excel_storage_path,
                    mime_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                )
                excel_url = excel_result.storage_url
                
            except Exception as e:
                self.logger.warning("storage_upload_failed", error=str(e))
            
            # 5. Send email (if enabled)
            emails_sent_to = []
            distribution_status = "skipped"
            
            if send_email and self.tenant.notifications.email_recipients:
                self.logger.info("sending_email_notifications")
                
                try:
                    # TODO: Implement actual email sending
                    # For now, just log
                    emails_sent_to = list(self.tenant.notifications.email_recipients)
                    distribution_status = "simulated"
                    
                    self.logger.info(
                        "email_would_be_sent",
                        recipients=emails_sent_to,
                    )
                except Exception as e:
                    self.logger.warning("email_send_failed", error=str(e))
                    distribution_status = "failed"
            
            # Calculate total time
            generation_time_ms = int((time.perf_counter() - start_time) * 1000)
            
            result = ReportResult(
                tenant_id=self.tenant.tenant_id,
                report_year=year,
                report_month=month,
                pdf_path=pdf_path,
                pdf_url=pdf_url,
                pdf_hash=pdf_hash,
                excel_path=excel_path,
                excel_url=excel_url,
                excel_hash=excel_hash,
                data_hash=data_hash,
                total_cases=kpis.get("total_cases", 0),
                total_amount=kpis.get("total_invoiced", 0),
                generation_time_ms=generation_time_ms,
                emails_sent_to=emails_sent_to,
                distribution_status=distribution_status,
            )
            
            self.logger.info(
                "monthly_close_completed",
                tenant_id=self.tenant.tenant_id,
                year=year,
                month=month,
                total_cases=result.total_cases,
                generation_time_ms=generation_time_ms,
                pdf_hash=pdf_hash[:16],
            )
            
            return result
            
        except Exception as e:
            self.logger.exception(
                "monthly_close_failed",
                tenant_id=self.tenant.tenant_id,
                year=year,
                month=month,
                error=str(e),
            )
            raise
    
    async def regenerate_report(
        self,
        year: int,
        month: int,
        reason: str,
    ) -> ReportResult:
        """
        Regenerate a report (with audit trail).
        
        Args:
            year: Report year
            month: Report month
            reason: Reason for regeneration
            
        Returns:
            New ReportResult
        """
        self.logger.info(
            "report_regeneration_requested",
            tenant_id=self.tenant.tenant_id,
            year=year,
            month=month,
            reason=reason,
        )
        
        # TODO: Add to audit trail
        
        return await self.generate_monthly_close(
            year=year,
            month=month,
            send_email=False,  # Don't resend on regeneration
        )
