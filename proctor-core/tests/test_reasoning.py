"""Tests for reasoning logic and discrepancy detection."""

from decimal import Decimal

import pytest

from src.agent.nodes.reasoning import compare_line_items
from src.models.invoice import InvoiceLineItem
from src.models.purchase_order import PurchaseOrderLineItem
from src.models.discrepancy import DiscrepancyType, Severity


class TestCompareLineItems:
    """Tests for line item comparison logic."""

    def test_matching_items_no_discrepancy(self):
        """Test that matching items produce no discrepancies."""
        invoice_item = InvoiceLineItem(
            sku="SKU-001",
            description="Widget",
            quantity=100,
            unit_price=Decimal("25.00"),
            total=Decimal("2500.00"),
        )
        po_item = PurchaseOrderLineItem(
            sku="SKU-001",
            description="Widget",
            quantity_ordered=100,
            quantity_received=0,
            unit_price=Decimal("25.00"),
        )

        discrepancies = compare_line_items(invoice_item, po_item, threshold=0.05)
        assert len(discrepancies) == 0

    def test_quantity_mismatch_detected(self):
        """Test that quantity mismatch is detected."""
        invoice_item = InvoiceLineItem(
            sku="SKU-001",
            description="Widget",
            quantity=110,  # Different from PO
            unit_price=Decimal("25.00"),
            total=Decimal("2750.00"),
        )
        po_item = PurchaseOrderLineItem(
            sku="SKU-001",
            description="Widget",
            quantity_ordered=100,
            quantity_received=0,
            unit_price=Decimal("25.00"),
        )

        discrepancies = compare_line_items(invoice_item, po_item, threshold=0.05)

        assert len(discrepancies) == 1
        assert discrepancies[0].type == DiscrepancyType.QUANTITY_MISMATCH
        assert discrepancies[0].sku == "SKU-001"
        assert discrepancies[0].expected_value == "100"
        assert discrepancies[0].actual_value == "110"
        assert discrepancies[0].difference == Decimal("10")

    def test_price_mismatch_detected(self):
        """Test that price mismatch is detected."""
        invoice_item = InvoiceLineItem(
            sku="SKU-001",
            description="Widget",
            quantity=100,
            unit_price=Decimal("30.00"),  # Different from PO
            total=Decimal("3000.00"),
        )
        po_item = PurchaseOrderLineItem(
            sku="SKU-001",
            description="Widget",
            quantity_ordered=100,
            quantity_received=0,
            unit_price=Decimal("25.00"),
        )

        discrepancies = compare_line_items(invoice_item, po_item, threshold=0.05)

        assert len(discrepancies) == 1
        assert discrepancies[0].type == DiscrepancyType.PRICE_MISMATCH
        assert discrepancies[0].difference == Decimal("5.00")

    def test_multiple_discrepancies(self):
        """Test detection of multiple discrepancies on same item."""
        invoice_item = InvoiceLineItem(
            sku="SKU-001",
            description="Widget",
            quantity=110,
            unit_price=Decimal("30.00"),
            total=Decimal("3300.00"),
        )
        po_item = PurchaseOrderLineItem(
            sku="SKU-001",
            description="Widget",
            quantity_ordered=100,
            quantity_received=0,
            unit_price=Decimal("25.00"),
        )

        discrepancies = compare_line_items(invoice_item, po_item, threshold=0.05)

        assert len(discrepancies) == 2
        types = {d.type for d in discrepancies}
        assert DiscrepancyType.QUANTITY_MISMATCH in types
        assert DiscrepancyType.PRICE_MISMATCH in types

    def test_human_review_flag_for_large_discrepancy(self):
        """Test that large discrepancies require human review."""
        invoice_item = InvoiceLineItem(
            sku="SKU-001",
            description="Widget",
            quantity=200,  # 100% more than PO
            unit_price=Decimal("25.00"),
            total=Decimal("5000.00"),
        )
        po_item = PurchaseOrderLineItem(
            sku="SKU-001",
            description="Widget",
            quantity_ordered=100,
            quantity_received=0,
            unit_price=Decimal("25.00"),
        )

        discrepancies = compare_line_items(invoice_item, po_item, threshold=0.05)

        assert len(discrepancies) == 1
        assert discrepancies[0].requires_human_review is True

    def test_small_discrepancy_no_human_review(self):
        """Test that small discrepancies don't require human review."""
        invoice_item = InvoiceLineItem(
            sku="SKU-001",
            description="Widget",
            quantity=101,  # 1% more
            unit_price=Decimal("25.00"),
            total=Decimal("2525.00"),
        )
        po_item = PurchaseOrderLineItem(
            sku="SKU-001",
            description="Widget",
            quantity_ordered=100,
            quantity_received=0,
            unit_price=Decimal("25.00"),
        )

        discrepancies = compare_line_items(invoice_item, po_item, threshold=0.05)

        assert len(discrepancies) == 1
        # 1% is below 5% threshold
        assert discrepancies[0].requires_human_review is False


class TestDiscrepancySeverityAssignment:
    """Tests for severity assignment in discrepancies."""

    def test_small_quantity_diff_low_severity(self):
        """Test that small quantity difference gets low severity."""
        invoice_item = InvoiceLineItem(
            sku="SKU-001",
            description="Widget",
            quantity=102,  # 2% difference
            unit_price=Decimal("25.00"),
            total=Decimal("2550.00"),
        )
        po_item = PurchaseOrderLineItem(
            sku="SKU-001",
            description="Widget",
            quantity_ordered=100,
            quantity_received=0,
            unit_price=Decimal("25.00"),
        )

        discrepancies = compare_line_items(invoice_item, po_item, threshold=0.05)
        assert discrepancies[0].severity == Severity.LOW

    def test_large_price_diff_high_severity(self):
        """Test that large price difference gets high severity."""
        invoice_item = InvoiceLineItem(
            sku="SKU-001",
            description="Widget",
            quantity=100,
            unit_price=Decimal("40.00"),  # 60% higher
            total=Decimal("4000.00"),
        )
        po_item = PurchaseOrderLineItem(
            sku="SKU-001",
            description="Widget",
            quantity_ordered=100,
            quantity_received=0,
            unit_price=Decimal("25.00"),
        )

        discrepancies = compare_line_items(invoice_item, po_item, threshold=0.05)
        assert discrepancies[0].severity in [Severity.HIGH, Severity.CRITICAL]
