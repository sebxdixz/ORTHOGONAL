"""
ARBITER Math Engine - Deterministic Price Validation

🚫 NO LLM CALLS - Pure Python/NumPy calculations only.

This module handles all numerical computations for pricing integrity:
- Margin calculations
- Discount validation
- Price variance detection
- Tax computations
- Currency conversions
"""

from dataclasses import dataclass, field
from decimal import Decimal, ROUND_HALF_UP
from enum import Enum
from typing import Any

import structlog


logger = structlog.get_logger(__name__)


class DiscrepancyType(str, Enum):
    """Types of pricing discrepancies."""
    PRICE_MISMATCH = "price_mismatch"
    QUANTITY_MISMATCH = "quantity_mismatch"
    TAX_MISMATCH = "tax_mismatch"
    DISCOUNT_INVALID = "discount_invalid"
    MARGIN_BELOW_THRESHOLD = "margin_below_threshold"
    CURRENCY_MISMATCH = "currency_mismatch"
    TOTAL_MISMATCH = "total_mismatch"
    UNIT_PRICE_MISMATCH = "unit_price_mismatch"


class Severity(str, Enum):
    """Discrepancy severity levels."""
    LOW = "low"        # < 1% variance
    MEDIUM = "medium"  # 1-5% variance
    HIGH = "high"      # 5-10% variance
    CRITICAL = "critical"  # > 10% variance


@dataclass
class PriceDiscrepancy:
    """A detected price discrepancy."""
    type: DiscrepancyType
    severity: Severity
    expected: Decimal
    actual: Decimal
    difference: Decimal
    difference_percent: Decimal
    field: str
    message: str
    line_item: int | None = None


@dataclass
class ValidationResult:
    """Result of price validation."""
    is_valid: bool
    total_variance: Decimal
    discrepancies: list[PriceDiscrepancy] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    
    @property
    def has_critical(self) -> bool:
        return any(d.severity == Severity.CRITICAL for d in self.discrepancies)
    
    @property
    def total_discrepancy_amount(self) -> Decimal:
        return sum(abs(d.difference) for d in self.discrepancies)


class ArbiterMathEngine:
    """
    Deterministic math engine for pricing validation.
    
    ⚠️ IMPORTANT: This class NEVER calls any LLM.
    All operations are pure mathematical computations.
    
    Usage:
        engine = ArbiterMathEngine()
        result = engine.validate_invoice_vs_po(invoice_data, po_data)
    """
    
    # Thresholds
    DEFAULT_TOLERANCE_PERCENT = Decimal("0.01")  # 1%
    MARGIN_MINIMUM = Decimal("0.15")  # 15% minimum margin
    TAX_TOLERANCE = Decimal("0.001")  # 0.1% for tax calculations
    
    def __init__(
        self,
        tolerance_percent: Decimal | None = None,
        margin_minimum: Decimal | None = None,
    ):
        """
        Initialize engine.
        
        Args:
            tolerance_percent: Acceptable variance threshold
            margin_minimum: Minimum required margin
        """
        self.tolerance = tolerance_percent or self.DEFAULT_TOLERANCE_PERCENT
        self.margin_min = margin_minimum or self.MARGIN_MINIMUM
        self.logger = structlog.get_logger(__name__)
    
    def _to_decimal(self, value: Any) -> Decimal:
        """Convert any numeric value to Decimal."""
        if isinstance(value, Decimal):
            return value
        if value is None:
            return Decimal("0")
        return Decimal(str(value))
    
    def _round(self, value: Decimal, places: int = 2) -> Decimal:
        """Round to specified decimal places."""
        quantize_str = "0." + "0" * places
        return value.quantize(Decimal(quantize_str), rounding=ROUND_HALF_UP)
    
    def _calculate_variance(
        self,
        expected: Decimal,
        actual: Decimal,
    ) -> tuple[Decimal, Decimal]:
        """
        Calculate absolute and percentage variance.
        
        Returns:
            Tuple of (absolute_difference, percentage_difference)
        """
        diff = actual - expected
        
        if expected == Decimal("0"):
            pct = Decimal("100") if actual != Decimal("0") else Decimal("0")
        else:
            pct = (diff / expected) * Decimal("100")
        
        return diff, abs(pct)
    
    def _get_severity(self, pct_variance: Decimal) -> Severity:
        """Determine severity based on percentage variance."""
        pct = abs(pct_variance)
        
        if pct > Decimal("10"):
            return Severity.CRITICAL
        elif pct > Decimal("5"):
            return Severity.HIGH
        elif pct > Decimal("1"):
            return Severity.MEDIUM
        else:
            return Severity.LOW
    
    def calculate_margin(
        self,
        cost: Decimal | float,
        price: Decimal | float,
    ) -> Decimal:
        """
        Calculate profit margin.
        
        Formula: margin = (price - cost) / price
        
        Args:
            cost: Cost/purchase price
            price: Selling price
            
        Returns:
            Margin as decimal (0.25 = 25%)
        """
        cost = self._to_decimal(cost)
        price = self._to_decimal(price)
        
        if price == Decimal("0"):
            return Decimal("0")
        
        margin = (price - cost) / price
        return self._round(margin, 4)
    
    def calculate_markup(
        self,
        cost: Decimal | float,
        price: Decimal | float,
    ) -> Decimal:
        """
        Calculate markup percentage.
        
        Formula: markup = (price - cost) / cost
        
        Args:
            cost: Cost/purchase price
            price: Selling price
            
        Returns:
            Markup as decimal (0.50 = 50%)
        """
        cost = self._to_decimal(cost)
        price = self._to_decimal(price)
        
        if cost == Decimal("0"):
            return Decimal("0")
        
        markup = (price - cost) / cost
        return self._round(markup, 4)
    
    def validate_line_item(
        self,
        po_qty: int | Decimal,
        po_unit_price: Decimal | float,
        inv_qty: int | Decimal,
        inv_unit_price: Decimal | float,
        line_number: int = 1,
    ) -> list[PriceDiscrepancy]:
        """
        Validate a single line item between PO and Invoice.
        
        Args:
            po_qty: Quantity on PO
            po_unit_price: Unit price on PO
            inv_qty: Quantity on invoice
            inv_unit_price: Unit price on invoice
            line_number: Line item number for reference
            
        Returns:
            List of discrepancies found
        """
        discrepancies = []
        
        po_qty = self._to_decimal(po_qty)
        po_price = self._to_decimal(po_unit_price)
        inv_qty = self._to_decimal(inv_qty)
        inv_price = self._to_decimal(inv_unit_price)
        
        # Check quantity
        if po_qty != inv_qty:
            diff, pct = self._calculate_variance(po_qty, inv_qty)
            discrepancies.append(PriceDiscrepancy(
                type=DiscrepancyType.QUANTITY_MISMATCH,
                severity=self._get_severity(pct),
                expected=po_qty,
                actual=inv_qty,
                difference=diff,
                difference_percent=pct,
                field="quantity",
                message=f"Line {line_number}: Quantity mismatch (PO: {po_qty}, Invoice: {inv_qty})",
                line_item=line_number,
            ))
        
        # Check unit price
        diff, pct = self._calculate_variance(po_price, inv_price)
        if pct > self.tolerance * 100:
            discrepancies.append(PriceDiscrepancy(
                type=DiscrepancyType.UNIT_PRICE_MISMATCH,
                severity=self._get_severity(pct),
                expected=po_price,
                actual=inv_price,
                difference=diff,
                difference_percent=pct,
                field="unit_price",
                message=f"Line {line_number}: Unit price variance {pct:.2f}% (PO: ${po_price}, Invoice: ${inv_price})",
                line_item=line_number,
            ))
        
        # Check line total
        po_total = po_qty * po_price
        inv_total = inv_qty * inv_price
        
        diff, pct = self._calculate_variance(po_total, inv_total)
        if pct > self.tolerance * 100:
            discrepancies.append(PriceDiscrepancy(
                type=DiscrepancyType.TOTAL_MISMATCH,
                severity=self._get_severity(pct),
                expected=po_total,
                actual=inv_total,
                difference=diff,
                difference_percent=pct,
                field="line_total",
                message=f"Line {line_number}: Total variance {pct:.2f}% (${diff:+.2f})",
                line_item=line_number,
            ))
        
        return discrepancies
    
    def validate_totals(
        self,
        po_subtotal: Decimal | float,
        po_tax: Decimal | float,
        po_total: Decimal | float,
        inv_subtotal: Decimal | float,
        inv_tax: Decimal | float,
        inv_total: Decimal | float,
    ) -> list[PriceDiscrepancy]:
        """
        Validate document totals.
        
        Args:
            po_*: Purchase order amounts
            inv_*: Invoice amounts
            
        Returns:
            List of discrepancies found
        """
        discrepancies = []
        
        po_sub = self._to_decimal(po_subtotal)
        po_t = self._to_decimal(po_tax)
        po_tot = self._to_decimal(po_total)
        inv_sub = self._to_decimal(inv_subtotal)
        inv_t = self._to_decimal(inv_tax)
        inv_tot = self._to_decimal(inv_total)
        
        # Subtotal
        diff, pct = self._calculate_variance(po_sub, inv_sub)
        if pct > self.tolerance * 100:
            discrepancies.append(PriceDiscrepancy(
                type=DiscrepancyType.PRICE_MISMATCH,
                severity=self._get_severity(pct),
                expected=po_sub,
                actual=inv_sub,
                difference=diff,
                difference_percent=pct,
                field="subtotal",
                message=f"Subtotal variance: {pct:.2f}% (${diff:+.2f})",
            ))
        
        # Tax
        diff, pct = self._calculate_variance(po_t, inv_t)
        if pct > self.TAX_TOLERANCE * 100:
            discrepancies.append(PriceDiscrepancy(
                type=DiscrepancyType.TAX_MISMATCH,
                severity=self._get_severity(pct),
                expected=po_t,
                actual=inv_t,
                difference=diff,
                difference_percent=pct,
                field="tax",
                message=f"Tax variance: {pct:.2f}% (${diff:+.2f})",
            ))
        
        # Grand total
        diff, pct = self._calculate_variance(po_tot, inv_tot)
        if pct > self.tolerance * 100:
            discrepancies.append(PriceDiscrepancy(
                type=DiscrepancyType.TOTAL_MISMATCH,
                severity=self._get_severity(pct),
                expected=po_tot,
                actual=inv_tot,
                difference=diff,
                difference_percent=pct,
                field="total",
                message=f"Total variance: {pct:.2f}% (${diff:+.2f})",
            ))
        
        return discrepancies
    
    def validate_discount(
        self,
        original_price: Decimal | float,
        discounted_price: Decimal | float,
        stated_discount_percent: Decimal | float,
    ) -> PriceDiscrepancy | None:
        """
        Validate that applied discount matches stated discount.
        
        Args:
            original_price: Original/list price
            discounted_price: Price after discount
            stated_discount_percent: Claimed discount percentage
            
        Returns:
            Discrepancy if discount doesn't match, None otherwise
        """
        orig = self._to_decimal(original_price)
        disc = self._to_decimal(discounted_price)
        stated = self._to_decimal(stated_discount_percent)
        
        if orig == Decimal("0"):
            return None
        
        # Calculate actual discount percentage
        actual_discount = ((orig - disc) / orig) * Decimal("100")
        
        diff = actual_discount - stated
        
        # Allow small tolerance for rounding
        if abs(diff) > Decimal("0.5"):  # 0.5% tolerance
            return PriceDiscrepancy(
                type=DiscrepancyType.DISCOUNT_INVALID,
                severity=Severity.HIGH if abs(diff) > Decimal("2") else Severity.MEDIUM,
                expected=stated,
                actual=actual_discount,
                difference=diff,
                difference_percent=abs(diff),
                field="discount",
                message=f"Discount mismatch: stated {stated}% but actual is {actual_discount:.2f}%",
            )
        
        return None
    
    def validate_margin(
        self,
        cost: Decimal | float,
        selling_price: Decimal | float,
        item_name: str = "",
    ) -> PriceDiscrepancy | None:
        """
        Check if margin meets minimum threshold.
        
        Args:
            cost: Item cost
            selling_price: Selling price
            item_name: Item name for message
            
        Returns:
            Discrepancy if margin below threshold, None otherwise
        """
        margin = self.calculate_margin(cost, selling_price)
        
        if margin < self.margin_min:
            return PriceDiscrepancy(
                type=DiscrepancyType.MARGIN_BELOW_THRESHOLD,
                severity=Severity.CRITICAL if margin < Decimal("0") else Severity.HIGH,
                expected=self.margin_min,
                actual=margin,
                difference=margin - self.margin_min,
                difference_percent=(margin - self.margin_min) * 100,
                field="margin",
                message=f"Margin {margin:.2%} below minimum {self.margin_min:.2%}" + 
                       (f" for '{item_name}'" if item_name else ""),
            )
        
        return None
    
    def validate_invoice_vs_po(
        self,
        invoice_data: dict[str, Any],
        po_data: dict[str, Any],
    ) -> ValidationResult:
        """
        Complete validation of invoice against purchase order.
        
        Args:
            invoice_data: Invoice data dict with line_items, subtotal, tax, total
            po_data: PO data dict with same structure
            
        Returns:
            ValidationResult with all discrepancies
        """
        discrepancies = []
        warnings = []
        
        self.logger.info(
            "validating_invoice_vs_po",
            invoice_total=invoice_data.get("total"),
            po_total=po_data.get("total"),
        )
        
        # Validate line items
        inv_items = invoice_data.get("line_items", [])
        po_items = po_data.get("line_items", [])
        
        # Match by SKU/item_id if available
        po_item_map = {
            item.get("sku") or item.get("item_id") or item.get("description", ""): item
            for item in po_items
        }
        
        for idx, inv_item in enumerate(inv_items, 1):
            inv_key = inv_item.get("sku") or inv_item.get("item_id") or inv_item.get("description", "")
            po_item = po_item_map.get(inv_key)
            
            if po_item:
                item_discrepancies = self.validate_line_item(
                    po_qty=po_item.get("quantity", 0),
                    po_unit_price=po_item.get("unit_price", 0),
                    inv_qty=inv_item.get("quantity", 0),
                    inv_unit_price=inv_item.get("unit_price", 0),
                    line_number=idx,
                )
                discrepancies.extend(item_discrepancies)
            else:
                warnings.append(f"Line {idx}: Item '{inv_key}' not found in PO")
        
        # Validate totals
        total_discrepancies = self.validate_totals(
            po_subtotal=po_data.get("subtotal", 0),
            po_tax=po_data.get("tax", 0),
            po_total=po_data.get("total", 0),
            inv_subtotal=invoice_data.get("subtotal", 0),
            inv_tax=invoice_data.get("tax", 0),
            inv_total=invoice_data.get("total", 0),
        )
        discrepancies.extend(total_discrepancies)
        
        # Calculate total variance
        inv_total = self._to_decimal(invoice_data.get("total", 0))
        po_total = self._to_decimal(po_data.get("total", 0))
        total_variance = abs(inv_total - po_total)
        
        is_valid = len(discrepancies) == 0
        
        self.logger.info(
            "validation_complete",
            is_valid=is_valid,
            discrepancy_count=len(discrepancies),
            total_variance=float(total_variance),
            has_critical=any(d.severity == Severity.CRITICAL for d in discrepancies),
        )
        
        return ValidationResult(
            is_valid=is_valid,
            total_variance=total_variance,
            discrepancies=discrepancies,
            warnings=warnings,
        )
    
    def recalculate_totals(
        self,
        line_items: list[dict[str, Any]],
        tax_rate: Decimal | float = Decimal("0"),
        discount_percent: Decimal | float = Decimal("0"),
    ) -> dict[str, Decimal]:
        """
        Recalculate document totals from line items.
        
        Args:
            line_items: List of {quantity, unit_price} dicts
            tax_rate: Tax rate as decimal (0.08 = 8%)
            discount_percent: Discount as percent (5 = 5%)
            
        Returns:
            Dict with subtotal, discount, tax, total
        """
        tax_rate = self._to_decimal(tax_rate)
        discount = self._to_decimal(discount_percent) / Decimal("100")
        
        subtotal = Decimal("0")
        
        for item in line_items:
            qty = self._to_decimal(item.get("quantity", 1))
            price = self._to_decimal(item.get("unit_price", 0))
            subtotal += qty * price
        
        discount_amount = self._round(subtotal * discount)
        after_discount = subtotal - discount_amount
        tax_amount = self._round(after_discount * tax_rate)
        total = after_discount + tax_amount
        
        return {
            "subtotal": self._round(subtotal),
            "discount": discount_amount,
            "after_discount": self._round(after_discount),
            "tax": tax_amount,
            "total": self._round(total),
        }
