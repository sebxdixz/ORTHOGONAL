"""Discrepancy detection models."""

from decimal import Decimal
from enum import Enum
from uuid import uuid4

from pydantic import BaseModel, Field


class DiscrepancyType(str, Enum):
    """Types of discrepancies that can be detected."""

    QUANTITY_MISMATCH = "quantity_mismatch"
    PRICE_MISMATCH = "price_mismatch"
    SKU_NOT_FOUND = "sku_not_found"
    SKU_NOT_IN_PO = "sku_not_in_po"
    TOTAL_MISMATCH = "total_mismatch"
    DATE_ANOMALY = "date_anomaly"
    VENDOR_MISMATCH = "vendor_mismatch"
    CURRENCY_MISMATCH = "currency_mismatch"
    DUPLICATE_INVOICE = "duplicate_invoice"


class Severity(str, Enum):
    """Severity levels for discrepancies."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class DiscrepancyModel(BaseModel):
    """Model representing a detected discrepancy between Invoice and PO."""

    model_config = {"strict": True}

    discrepancy_id: str = Field(default_factory=lambda: str(uuid4()))
    type: DiscrepancyType
    severity: Severity

    field: str = Field(..., description="Field where discrepancy was found")
    sku: str | None = Field(default=None, description="Related SKU if applicable")

    expected_value: str = Field(..., description="Value expected (from PO)")
    actual_value: str = Field(..., description="Value found (from Invoice)")

    difference: Decimal | None = Field(
        default=None, description="Numeric difference if applicable"
    )
    difference_percentage: float | None = Field(
        default=None, description="Percentage difference"
    )

    requires_human_review: bool = Field(
        default=False, description="Flag if human review is mandatory"
    )
    auto_resolvable: bool = Field(
        default=False, description="Flag if can be auto-resolved"
    )
    notes: str | None = Field(default=None, max_length=1000)

    @property
    def is_critical(self) -> bool:
        """Check if discrepancy is critical."""
        return self.severity == Severity.CRITICAL

    @property
    def formatted_difference(self) -> str:
        """Get human-readable difference."""
        if self.difference is not None:
            sign = "+" if self.difference > 0 else ""
            return f"{sign}{self.difference}"
        if self.difference_percentage is not None:
            sign = "+" if self.difference_percentage > 0 else ""
            return f"{sign}{self.difference_percentage:.2f}%"
        return "N/A"

    def to_summary(self) -> str:
        """Generate a human-readable summary of the discrepancy."""
        summary = f"[{self.severity.value.upper()}] {self.type.value}: "
        summary += f"{self.field} - Expected: {self.expected_value}, Got: {self.actual_value}"
        if self.sku:
            summary += f" (SKU: {self.sku})"
        if self.difference is not None:
            summary += f" | Diff: {self.formatted_difference}"
        return summary


def calculate_severity(
    discrepancy_type: DiscrepancyType,
    difference_percentage: float | None = None,
    difference_amount: Decimal | None = None,
) -> Severity:
    """Calculate severity based on discrepancy type and magnitude."""
    
    # Critical types always high severity
    if discrepancy_type in [
        DiscrepancyType.VENDOR_MISMATCH,
        DiscrepancyType.DUPLICATE_INVOICE,
    ]:
        return Severity.CRITICAL

    if discrepancy_type == DiscrepancyType.CURRENCY_MISMATCH:
        return Severity.HIGH

    # For numeric discrepancies, use thresholds
    if difference_percentage is not None:
        abs_pct = abs(difference_percentage)
        if abs_pct > 0.20:  # > 20%
            return Severity.CRITICAL
        elif abs_pct > 0.10:  # > 10%
            return Severity.HIGH
        elif abs_pct > 0.05:  # > 5%
            return Severity.MEDIUM
        else:
            return Severity.LOW

    if difference_amount is not None:
        abs_amt = abs(difference_amount)
        if abs_amt > Decimal("10000"):
            return Severity.CRITICAL
        elif abs_amt > Decimal("1000"):
            return Severity.HIGH
        elif abs_amt > Decimal("100"):
            return Severity.MEDIUM
        else:
            return Severity.LOW

    # Default for unknown cases
    return Severity.MEDIUM
