"""Pytest fixtures for PROCTOR tests."""

from datetime import date, timedelta
from decimal import Decimal

import pytest

from src.agent.state import create_initial_state, ProctorState
from src.models.invoice import InvoiceLineItem, InvoiceModel
from src.models.purchase_order import (
    POStatus,
    PurchaseOrderLineItem,
    PurchaseOrderModel,
)


@pytest.fixture
def sample_invoice_line_items() -> list[InvoiceLineItem]:
    """Sample invoice line items."""
    return [
        InvoiceLineItem(
            sku="SKU-A001",
            description="Widget Type A",
            quantity=100,
            unit_price=Decimal("25.00"),
            total=Decimal("2500.00"),
        ),
        InvoiceLineItem(
            sku="SKU-B002",
            description="Widget Type B",
            quantity=50,
            unit_price=Decimal("45.00"),
            total=Decimal("2250.00"),
        ),
    ]


@pytest.fixture
def sample_invoice(sample_invoice_line_items) -> InvoiceModel:
    """Sample valid invoice."""
    return InvoiceModel(
        invoice_number="INV-2024001",
        vendor_id="VENDOR-001",
        vendor_name="Acme Supplies Inc.",
        vendor_email="billing@acme.com",
        issue_date=date.today() - timedelta(days=2),
        due_date=date.today() + timedelta(days=28),
        currency="USD",
        line_items=sample_invoice_line_items,
        subtotal=Decimal("4750.00"),
        tax_rate=Decimal("0.00"),
        tax=Decimal("0.00"),
        total=Decimal("4750.00"),
        po_reference="PO-2024001",
    )


@pytest.fixture
def sample_po_line_items() -> list[PurchaseOrderLineItem]:
    """Sample PO line items."""
    return [
        PurchaseOrderLineItem(
            sku="SKU-A001",
            description="Widget Type A",
            quantity_ordered=100,
            quantity_received=0,
            unit_price=Decimal("25.00"),
        ),
        PurchaseOrderLineItem(
            sku="SKU-B002",
            description="Widget Type B",
            quantity_ordered=50,
            quantity_received=0,
            unit_price=Decimal("45.00"),
        ),
    ]


@pytest.fixture
def sample_po(sample_po_line_items) -> PurchaseOrderModel:
    """Sample valid purchase order."""
    return PurchaseOrderModel(
        po_number="PO-2024001",
        vendor_id="VENDOR-001",
        vendor_name="Acme Supplies Inc.",
        created_date=date.today() - timedelta(days=30),
        expected_delivery=date.today() + timedelta(days=5),
        currency="USD",
        status=POStatus.OPEN,
        line_items=sample_po_line_items,
        total_amount=Decimal("4750.00"),
    )


@pytest.fixture
def initial_state() -> ProctorState:
    """Initial empty state for testing."""
    return create_initial_state(
        raw_input={"type": "invoice_key", "invoice_key": "invoice_normal"},
        trace_id="TEST-TRACE-001",
    )


@pytest.fixture
def state_with_invoice(sample_invoice) -> ProctorState:
    """State with invoice data populated."""
    state = create_initial_state(trace_id="TEST-TRACE-002")
    return ProctorState(
        **state,
        invoice_data=sample_invoice.model_dump(mode="json"),
    )


@pytest.fixture
def invoice_with_quantity_mismatch() -> dict:
    """Invoice dict with quantity mismatch for testing."""
    return {
        "invoice_number": "INV-2024003",
        "vendor_id": "VENDOR-001",
        "vendor_name": "Acme Supplies Inc.",
        "issue_date": str(date.today() - timedelta(days=1)),
        "due_date": str(date.today() + timedelta(days=29)),
        "currency": "USD",
        "line_items": [
            {
                "sku": "SKU-A001",
                "description": "Widget Type A",
                "quantity": 110,  # PO has 100
                "unit_price": "25.00",
                "total": "2750.00",
            },
        ],
        "subtotal": "2750.00",
        "tax_rate": "0.00",
        "tax": "0.00",
        "total": "2750.00",
        "po_reference": "PO-2024001",
    }


@pytest.fixture
def invoice_with_price_mismatch() -> dict:
    """Invoice dict with price mismatch for testing."""
    return {
        "invoice_number": "INV-2024004",
        "vendor_id": "VENDOR-001",
        "vendor_name": "Acme Supplies Inc.",
        "issue_date": str(date.today() - timedelta(days=1)),
        "due_date": str(date.today() + timedelta(days=29)),
        "currency": "USD",
        "line_items": [
            {
                "sku": "SKU-A001",
                "description": "Widget Type A",
                "quantity": 100,
                "unit_price": "30.00",  # PO has 25.00
                "total": "3000.00",
            },
        ],
        "subtotal": "3000.00",
        "tax_rate": "0.00",
        "tax": "0.00",
        "total": "3000.00",
        "po_reference": "PO-2024001",
    }
