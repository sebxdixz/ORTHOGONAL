"""Fixtures for Closer module tests."""

import pytest
from decimal import Decimal
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from app.models.tenant import TenantConfig, ERPConfig, ThresholdConfig, NotificationConfig


@pytest.fixture
def sample_tenant_config():
    """Create a sample tenant config for testing."""
    return TenantConfig(
        tenant_id="tnt_test001",
        tenant_name="Test Corporation",
        tenant_slug="test-corp",
        is_active=True,
        plan="pro",
        erp=ERPConfig(
            erp_type="mock",
            base_url="https://mock.erp.local",
            credentials={},
        ),
        thresholds=ThresholdConfig(
            discrepancy_percentage=Decimal("0.05"),
            auto_approve_limit=Decimal("5000.00"),
            critical_threshold=Decimal("50000.00"),
        ),
        notifications=NotificationConfig(
            email_on_approval_required=True,
            email_recipients=["test@test.com"],
        ),
    )


@pytest.fixture
def sample_cases():
    """Create sample reconciliation cases."""
    return [
        {
            "id": str(uuid4()),
            "tenant_id": "tnt_test001",
            "vendor_id": "vnd_001",
            "trace_id": "trc_test001",
            "invoice_number": "INV-2026-001",
            "po_number": "PO-2026-001",
            "invoice_amount": Decimal("10000.00"),
            "po_amount": Decimal("10000.00"),
            "po_vs_invoice_diff": Decimal("0"),
            "status": "approved",
            "resolution": "auto_approved",
            "match_score": Decimal("1.0"),
            "confidence_score": Decimal("0.95"),
            "discrepancies": [],
            "fiscal_year": 2026,
            "fiscal_month": 1,
            "created_at": datetime.now(timezone.utc).isoformat(),
        },
        {
            "id": str(uuid4()),
            "tenant_id": "tnt_test001",
            "vendor_id": "vnd_001",
            "trace_id": "trc_test002",
            "invoice_number": "INV-2026-002",
            "po_number": "PO-2026-002",
            "invoice_amount": Decimal("5500.00"),
            "po_amount": Decimal("5000.00"),
            "po_vs_invoice_diff": Decimal("500.00"),
            "status": "approved",
            "resolution": "human_approved",
            "match_score": Decimal("0.85"),
            "confidence_score": Decimal("0.80"),
            "discrepancies": [
                {"type": "amount_mismatch", "difference": 500.00, "severity": "medium"}
            ],
            "fiscal_year": 2026,
            "fiscal_month": 1,
            "created_at": datetime.now(timezone.utc).isoformat(),
        },
        {
            "id": str(uuid4()),
            "tenant_id": "tnt_test001",
            "vendor_id": "vnd_002",
            "trace_id": "trc_test003",
            "invoice_number": "INV-2026-003",
            "po_number": "PO-2026-003",
            "invoice_amount": Decimal("8000.00"),
            "po_amount": Decimal("7500.00"),
            "po_vs_invoice_diff": Decimal("500.00"),
            "status": "rejected",
            "resolution": "rejected",
            "match_score": Decimal("0.6"),
            "confidence_score": Decimal("0.55"),
            "discrepancies": [
                {"type": "quantity_mismatch", "difference": 10, "severity": "high"}
            ],
            "fiscal_year": 2026,
            "fiscal_month": 1,
            "created_at": datetime.now(timezone.utc).isoformat(),
        },
    ]


@pytest.fixture
def sample_vendors():
    """Create sample vendor data."""
    return [
        {
            "vendor_id": "vnd_001",
            "vendor_code": "ACME-001",
            "vendor_name": "Acme Supplies",
            "total_cases": 2,
            "matched_cases": 2,
            "discrepancy_cases": 1,
            "total_invoiced": 15500.00,
            "total_variance": 500.00,
            "discrepancy_rate": 50.0,
            "avg_match_score": 0.925,
            "quality_grade": "A",
        },
        {
            "vendor_id": "vnd_002",
            "vendor_code": "GLOBAL-002",
            "vendor_name": "Global Parts Co",
            "total_cases": 1,
            "matched_cases": 0,
            "discrepancy_cases": 1,
            "total_invoiced": 8000.00,
            "total_variance": 500.00,
            "discrepancy_rate": 100.0,
            "avg_match_score": 0.6,
            "quality_grade": "D",
        },
    ]


@pytest.fixture
def sample_kpis():
    """Create sample KPIs."""
    return {
        "total_cases": 3,
        "total_matched": 2,
        "total_discrepancies": 2,
        "auto_approved": 1,
        "human_approved": 1,
        "rejected": 1,
        "claims_sent": 0,
        "total_invoiced": 23500.00,
        "total_variance": 1000.00,
        "match_rate": 66.67,
        "auto_approval_rate": 33.33,
        "variance_rate": 4.26,
        "avg_match_score": 0.817,
        "avg_processing_time_ms": 2500,
        "unique_vendors": 2,
    }


@pytest.fixture
def temp_output_dir(tmp_path):
    """Create a temporary output directory."""
    output_dir = tmp_path / "reports"
    output_dir.mkdir()
    return output_dir
