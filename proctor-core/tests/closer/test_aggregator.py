"""Tests for data aggregator."""

import pytest
from decimal import Decimal

from app.services.closer.aggregator import DataAggregator
from app.db.repositories.reconciliation import ReconciliationRepository, _CASES_STORE
from app.db.repositories.vendors import VendorRepository, _VENDORS_STORE


class TestDataAggregator:
    """Tests for DataAggregator."""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Clear stores before each test."""
        _CASES_STORE.clear()
        _VENDORS_STORE.clear()
    
    @pytest.fixture
    def aggregator(self):
        """Create aggregator instance."""
        return DataAggregator()
    
    @pytest.fixture
    async def populated_repos(self):
        """Populate repositories with test data."""
        case_repo = ReconciliationRepository()
        vendor_repo = VendorRepository()
        
        # Create vendors
        vendor1, _ = await vendor_repo.get_or_create(
            tenant_id="tnt_test",
            vendor_code="V001",
            name="Acme Corp",
        )
        
        vendor2, _ = await vendor_repo.get_or_create(
            tenant_id="tnt_test",
            vendor_code="V002",
            name="Global Inc",
        )
        
        # Create cases
        await case_repo.create(
            tenant_id="tnt_test",
            trace_id="trc_001",
            invoice_number="INV-001",
            invoice_amount=Decimal("1000.00"),
            vendor_id=vendor1["id"],
            po_amount=Decimal("1000.00"),
            status="approved",
            resolution="auto_approved",
            match_score=Decimal("1.0"),
            invoice_date="2026-01-15",
        )
        
        await case_repo.create(
            tenant_id="tnt_test",
            trace_id="trc_002",
            invoice_number="INV-002",
            invoice_amount=Decimal("2000.00"),
            vendor_id=vendor1["id"],
            po_amount=Decimal("1800.00"),
            status="approved",
            resolution="human_approved",
            match_score=Decimal("0.8"),
            discrepancies=[{"type": "amount_mismatch", "difference": 200}],
            invoice_date="2026-01-20",
        )
        
        await case_repo.create(
            tenant_id="tnt_test",
            trace_id="trc_003",
            invoice_number="INV-003",
            invoice_amount=Decimal("500.00"),
            vendor_id=vendor2["id"],
            po_amount=Decimal("500.00"),
            status="rejected",
            resolution="rejected",
            match_score=Decimal("0.5"),
            discrepancies=[{"type": "quantity_mismatch", "difference": 5}],
            invoice_date="2026-01-25",
        )
        
        return case_repo, vendor_repo
    
    @pytest.mark.asyncio
    async def test_get_cases_data(self, aggregator, populated_repos):
        """Test getting cases data."""
        cases = await aggregator.get_cases_data(
            tenant_id="tnt_test",
            year=2026,
            month=1,
        )
        
        assert len(cases) == 3
        assert all("case_id" in c for c in cases)
        assert all("invoice_number" in c for c in cases)
        assert all("variance_percentage" in c for c in cases)
    
    @pytest.mark.asyncio
    async def test_get_vendor_summary(self, aggregator, populated_repos):
        """Test getting vendor summary."""
        vendors = await aggregator.get_vendor_summary(
            tenant_id="tnt_test",
            year=2026,
            month=1,
        )
        
        assert len(vendors) == 2
        
        # Check vendor with most invoices is first
        assert vendors[0]["total_invoiced"] >= vendors[1]["total_invoiced"]
        
        # Check all required fields
        for vendor in vendors:
            assert "vendor_name" in vendor
            assert "total_cases" in vendor
            assert "discrepancy_rate" in vendor
            assert "quality_grade" in vendor
    
    @pytest.mark.asyncio
    async def test_get_kpis(self, aggregator, populated_repos):
        """Test getting KPIs."""
        kpis = await aggregator.get_kpis(
            tenant_id="tnt_test",
            year=2026,
            month=1,
        )
        
        assert kpis["total_cases"] == 3
        assert kpis["auto_approved"] == 1
        assert kpis["human_approved"] == 1
        assert kpis["rejected"] == 1
        assert kpis["total_invoiced"] == 3500.0
        assert "match_rate" in kpis
        assert "variance_rate" in kpis
    
    @pytest.mark.asyncio
    async def test_get_discrepancy_analysis(self, aggregator, populated_repos):
        """Test discrepancy analysis."""
        analysis = await aggregator.get_discrepancy_analysis(
            tenant_id="tnt_test",
            year=2026,
            month=1,
        )
        
        assert "amount_mismatch" in analysis
        assert "quantity_mismatch" in analysis
        
        assert analysis["amount_mismatch"]["count"] == 1
        assert analysis["quantity_mismatch"]["count"] == 1
    
    @pytest.mark.asyncio
    async def test_empty_period_returns_zeros(self, aggregator):
        """Test that empty period returns zero values."""
        kpis = await aggregator.get_kpis(
            tenant_id="tnt_nonexistent",
            year=2026,
            month=1,
        )
        
        assert kpis["total_cases"] == 0
        assert kpis["total_invoiced"] == 0
        assert kpis["match_rate"] == 0
