"""Tests for Pydantic models."""

from datetime import date, timedelta
from decimal import Decimal

import pytest
from pydantic import ValidationError

from src.models.invoice import InvoiceLineItem, InvoiceModel
from src.models.purchase_order import (
    POStatus,
    PurchaseOrderLineItem,
    PurchaseOrderModel,
)
from src.models.discrepancy import (
    DiscrepancyModel,
    DiscrepancyType,
    Severity,
    calculate_severity,
)


class TestInvoiceLineItem:
    """Tests for InvoiceLineItem model."""

    def test_valid_line_item(self):
        """Test creating a valid line item."""
        item = InvoiceLineItem(
            sku="SKU-001",
            description="Test Item",
            quantity=10,
            unit_price=Decimal("25.00"),
            total=Decimal("250.00"),
        )
        assert item.sku == "SKU-001"
        assert item.quantity == 10
        assert item.total == Decimal("250.00")

    def test_total_validation_fails(self):
        """Test that mismatched total raises error."""
        with pytest.raises(ValidationError) as exc_info:
            InvoiceLineItem(
                sku="SKU-001",
                description="Test Item",
                quantity=10,
                unit_price=Decimal("25.00"),
                total=Decimal("300.00"),  # Should be 250.00
            )
        assert "total" in str(exc_info.value).lower()

    def test_quantity_must_be_positive(self):
        """Test that quantity must be positive."""
        with pytest.raises(ValidationError):
            InvoiceLineItem(
                sku="SKU-001",
                description="Test Item",
                quantity=0,
                unit_price=Decimal("25.00"),
                total=Decimal("0.00"),
            )


class TestInvoiceModel:
    """Tests for InvoiceModel."""

    def test_valid_invoice(self, sample_invoice):
        """Test that sample invoice is valid."""
        assert sample_invoice.invoice_number == "INV-2024001"
        assert len(sample_invoice.line_items) == 2
        assert sample_invoice.total == Decimal("4750.00")

    def test_invoice_number_pattern(self):
        """Test invoice number pattern validation."""
        with pytest.raises(ValidationError):
            InvoiceModel(
                invoice_number="invalid",  # Must match pattern
                vendor_id="V001",
                vendor_name="Test",
                issue_date=date.today(),
                due_date=date.today() + timedelta(days=30),
                currency="USD",
                line_items=[
                    InvoiceLineItem(
                        sku="SKU-001",
                        description="Test",
                        quantity=1,
                        unit_price=Decimal("10.00"),
                        total=Decimal("10.00"),
                    )
                ],
                subtotal=Decimal("10.00"),
                tax=Decimal("0.00"),
                total=Decimal("10.00"),
            )

    def test_due_date_before_issue_date(self):
        """Test that due date cannot be before issue date."""
        with pytest.raises(ValidationError):
            InvoiceModel(
                invoice_number="INV-123456",
                vendor_id="V001",
                vendor_name="Test",
                issue_date=date.today(),
                due_date=date.today() - timedelta(days=1),  # Before issue
                currency="USD",
                line_items=[
                    InvoiceLineItem(
                        sku="SKU-001",
                        description="Test",
                        quantity=1,
                        unit_price=Decimal("10.00"),
                        total=Decimal("10.00"),
                    )
                ],
                subtotal=Decimal("10.00"),
                tax=Decimal("0.00"),
                total=Decimal("10.00"),
            )

    def test_get_skus(self, sample_invoice):
        """Test get_skus method."""
        skus = sample_invoice.get_skus()
        assert "SKU-A001" in skus
        assert "SKU-B002" in skus

    def test_get_line_by_sku(self, sample_invoice):
        """Test get_line_by_sku method."""
        item = sample_invoice.get_line_by_sku("SKU-A001")
        assert item is not None
        assert item.quantity == 100

        missing = sample_invoice.get_line_by_sku("NONEXISTENT")
        assert missing is None


class TestPurchaseOrderModel:
    """Tests for PurchaseOrderModel."""

    def test_valid_po(self, sample_po):
        """Test that sample PO is valid."""
        assert sample_po.po_number == "PO-2024001"
        assert sample_po.status == POStatus.OPEN
        assert len(sample_po.line_items) == 2

    def test_quantity_received_exceeds_ordered(self):
        """Test that received cannot exceed ordered."""
        with pytest.raises(ValidationError):
            PurchaseOrderLineItem(
                sku="SKU-001",
                description="Test",
                quantity_ordered=10,
                quantity_received=15,  # Exceeds ordered
                unit_price=Decimal("10.00"),
            )

    def test_is_fully_received(self, sample_po_line_items):
        """Test is_fully_received property."""
        po = PurchaseOrderModel(
            po_number="PO-123456",
            vendor_id="V001",
            vendor_name="Test",
            created_date=date.today(),
            expected_delivery=date.today() + timedelta(days=10),
            currency="USD",
            status=POStatus.OPEN,
            line_items=sample_po_line_items,
            total_amount=Decimal("4750.00"),
        )
        assert not po.is_fully_received

        # Mark all as received
        for item in po.line_items:
            item.quantity_received = item.quantity_ordered
        assert po.is_fully_received


class TestDiscrepancyModel:
    """Tests for DiscrepancyModel."""

    def test_create_discrepancy(self):
        """Test creating a discrepancy."""
        disc = DiscrepancyModel(
            type=DiscrepancyType.QUANTITY_MISMATCH,
            severity=Severity.MEDIUM,
            field="quantity",
            sku="SKU-001",
            expected_value="100",
            actual_value="110",
            difference=Decimal("10"),
            difference_percentage=10.0,
        )
        assert disc.type == DiscrepancyType.QUANTITY_MISMATCH
        assert disc.is_critical is False

    def test_critical_discrepancy(self):
        """Test critical discrepancy detection."""
        disc = DiscrepancyModel(
            type=DiscrepancyType.VENDOR_MISMATCH,
            severity=Severity.CRITICAL,
            field="vendor_id",
            expected_value="V001",
            actual_value="V999",
            requires_human_review=True,
        )
        assert disc.is_critical is True

    def test_to_summary(self):
        """Test summary generation."""
        disc = DiscrepancyModel(
            type=DiscrepancyType.PRICE_MISMATCH,
            severity=Severity.HIGH,
            field="unit_price",
            sku="SKU-001",
            expected_value="25.00",
            actual_value="30.00",
            difference=Decimal("5.00"),
        )
        summary = disc.to_summary()
        assert "HIGH" in summary
        assert "price_mismatch" in summary
        assert "SKU-001" in summary


class TestCalculateSeverity:
    """Tests for severity calculation."""

    def test_vendor_mismatch_is_critical(self):
        """Test that vendor mismatch is always critical."""
        severity = calculate_severity(DiscrepancyType.VENDOR_MISMATCH)
        assert severity == Severity.CRITICAL

    def test_large_percentage_is_critical(self):
        """Test that large percentage diff is critical."""
        severity = calculate_severity(
            DiscrepancyType.QUANTITY_MISMATCH,
            difference_percentage=0.25,  # 25%
        )
        assert severity == Severity.CRITICAL

    def test_small_percentage_is_low(self):
        """Test that small percentage diff is low."""
        severity = calculate_severity(
            DiscrepancyType.QUANTITY_MISMATCH,
            difference_percentage=0.02,  # 2%
        )
        assert severity == Severity.LOW

    def test_large_amount_is_critical(self):
        """Test that large amount diff is critical."""
        severity = calculate_severity(
            DiscrepancyType.TOTAL_MISMATCH,
            difference_amount=Decimal("15000"),
        )
        assert severity == Severity.CRITICAL
