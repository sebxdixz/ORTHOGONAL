"""Tests for MonthlyReporter."""

import pytest
from decimal import Decimal
from pathlib import Path

from app.services.closer.reporter import MonthlyReporter, ReportResult
from app.db.repositories.reconciliation import ReconciliationRepository, _CASES_STORE
from app.db.repositories.vendors import VendorRepository, _VENDORS_STORE


class TestMonthlyReporter:
    """Tests for MonthlyReporter orchestrator."""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Clear stores before each test."""
        _CASES_STORE.clear()
        _VENDORS_STORE.clear()
    
    @pytest.fixture
    async def populated_data(self):
        """Populate test data."""
        case_repo = ReconciliationRepository()
        vendor_repo = VendorRepository()
        
        vendor, _ = await vendor_repo.get_or_create(
            tenant_id="tnt_test001",
            vendor_code="V001",
            name="Test Vendor",
        )
        
        await case_repo.create(
            tenant_id="tnt_test001",
            trace_id="trc_001",
            invoice_number="INV-001",
            invoice_amount=Decimal("1000.00"),
            vendor_id=vendor["id"],
            po_amount=Decimal("1000.00"),
            status="approved",
            resolution="auto_approved",
            match_score=Decimal("1.0"),
            invoice_date="2026-01-15",
        )
        
        return case_repo, vendor_repo
    
    @pytest.mark.asyncio
    async def test_generate_monthly_close(
        self,
        sample_tenant_config,
        temp_output_dir,
        populated_data,
    ):
        """Test complete monthly close generation."""
        reporter = MonthlyReporter(tenant_config=sample_tenant_config)
        
        result = await reporter.generate_monthly_close(
            year=2026,
            month=1,
            output_dir=temp_output_dir,
            send_email=False,
        )
        
        assert isinstance(result, ReportResult)
        assert result.tenant_id == sample_tenant_config.tenant_id
        assert result.report_year == 2026
        assert result.report_month == 1
        assert result.total_cases >= 0
        assert len(result.data_hash) == 64
        assert result.generation_time_ms > 0
    
    @pytest.mark.asyncio
    async def test_generates_pdf_and_excel(
        self,
        sample_tenant_config,
        temp_output_dir,
        populated_data,
    ):
        """Test that both PDF and Excel are generated."""
        reporter = MonthlyReporter(tenant_config=sample_tenant_config)
        
        result = await reporter.generate_monthly_close(
            year=2026,
            month=1,
            output_dir=temp_output_dir,
            send_email=False,
        )
        
        # Check files exist (PDF might be HTML if weasyprint not available)
        assert result.pdf_path is not None
        assert result.pdf_path.exists()
        
        assert result.excel_path is not None
        assert result.excel_path.exists()
        assert result.excel_path.suffix == ".xlsx"
    
    @pytest.mark.asyncio
    async def test_hashes_are_calculated(
        self,
        sample_tenant_config,
        temp_output_dir,
        populated_data,
    ):
        """Test that integrity hashes are calculated."""
        reporter = MonthlyReporter(tenant_config=sample_tenant_config)
        
        result = await reporter.generate_monthly_close(
            year=2026,
            month=1,
            output_dir=temp_output_dir,
            send_email=False,
        )
        
        # Data hash
        assert len(result.data_hash) == 64
        assert all(c in "0123456789abcdef" for c in result.data_hash)
        
        # PDF hash
        assert len(result.pdf_hash) == 64
        
        # Excel hash
        assert len(result.excel_hash) == 64
    
    @pytest.mark.asyncio
    async def test_empty_period_still_generates(
        self,
        sample_tenant_config,
        temp_output_dir,
    ):
        """Test that report generates even with no data."""
        # No data populated
        reporter = MonthlyReporter(tenant_config=sample_tenant_config)
        
        result = await reporter.generate_monthly_close(
            year=2026,
            month=12,  # Empty month
            output_dir=temp_output_dir,
            send_email=False,
        )
        
        assert result.total_cases == 0
        assert result.pdf_path.exists()
        assert result.excel_path.exists()
    
    @pytest.mark.asyncio
    async def test_regenerate_report(
        self,
        sample_tenant_config,
        temp_output_dir,
        populated_data,
    ):
        """Test report regeneration."""
        reporter = MonthlyReporter(tenant_config=sample_tenant_config)
        
        # Generate first time
        result1 = await reporter.generate_monthly_close(
            year=2026,
            month=1,
            output_dir=temp_output_dir,
            send_email=False,
        )
        
        # Regenerate
        result2 = await reporter.regenerate_report(
            year=2026,
            month=1,
            reason="Test regeneration",
        )
        
        # Data hash should be the same (same data)
        assert result1.data_hash == result2.data_hash
        
        # But PDF hash might differ (different generation time embedded)
        assert result2.pdf_path.exists()
