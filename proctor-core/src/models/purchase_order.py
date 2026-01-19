"""Purchase Order data models with strict validation."""

from datetime import date
from decimal import Decimal
from enum import Enum
from typing import Self

from pydantic import BaseModel, Field, model_validator


class POStatus(str, Enum):
    """Purchase Order status values."""

    OPEN = "open"
    PARTIAL = "partial"
    COMPLETE = "complete"
    CANCELLED = "cancelled"


class PurchaseOrderLineItem(BaseModel):
    """Single line item in a Purchase Order."""

    model_config = {"strict": True}

    sku: str = Field(..., min_length=1, max_length=50)
    description: str = Field(..., min_length=1, max_length=500)
    quantity_ordered: int = Field(..., gt=0, description="Original quantity ordered")
    quantity_received: int = Field(..., ge=0, description="Quantity already received")
    unit_price: Decimal = Field(..., ge=0, decimal_places=2)

    @property
    def quantity_pending(self) -> int:
        """Calculate remaining quantity to receive."""
        return max(0, self.quantity_ordered - self.quantity_received)

    @property
    def line_total(self) -> Decimal:
        """Calculate total for this line item."""
        return Decimal(str(self.quantity_ordered)) * self.unit_price

    @model_validator(mode="after")
    def validate_quantities(self) -> Self:
        """Ensure received doesn't exceed ordered."""
        if self.quantity_received > self.quantity_ordered:
            raise ValueError(
                f"Quantity received ({self.quantity_received}) cannot exceed "
                f"quantity ordered ({self.quantity_ordered})"
            )
        return self


class PurchaseOrderModel(BaseModel):
    """Complete Purchase Order document model."""

    model_config = {"strict": True}

    po_number: str = Field(
        ...,
        pattern=r"^[A-Z]{2,4}-?\d{4,12}$",
        description="PO number (e.g., PO-123456, OC-20240001)",
    )
    vendor_id: str = Field(..., min_length=1, max_length=50)
    vendor_name: str = Field(..., min_length=1, max_length=200)

    created_date: date
    expected_delivery: date
    currency: str = Field(..., pattern=r"^[A-Z]{3}$")

    status: POStatus = Field(default=POStatus.OPEN)
    line_items: list[PurchaseOrderLineItem] = Field(..., min_length=1)

    total_amount: Decimal = Field(..., ge=0, decimal_places=2)
    notes: str | None = Field(default=None, max_length=2000)

    @property
    def computed_total(self) -> Decimal:
        """Calculate total from line items."""
        return sum(item.line_total for item in self.line_items)

    @property
    def is_fully_received(self) -> bool:
        """Check if all items have been received."""
        return all(item.quantity_pending == 0 for item in self.line_items)

    @property
    def total_pending_quantity(self) -> int:
        """Get total pending quantity across all items."""
        return sum(item.quantity_pending for item in self.line_items)

    def get_skus(self) -> list[str]:
        """Get list of all SKUs in the PO."""
        return [item.sku for item in self.line_items]

    def get_line_by_sku(self, sku: str) -> PurchaseOrderLineItem | None:
        """Find a line item by SKU."""
        for item in self.line_items:
            if item.sku == sku:
                return item
        return None

    @model_validator(mode="after")
    def validate_total(self) -> Self:
        """Validate that total matches sum of line items."""
        tolerance = Decimal("0.01")
        computed = self.computed_total
        if abs(self.total_amount - computed) > tolerance:
            raise ValueError(
                f"Total mismatch: declared {self.total_amount} != computed {computed}"
            )
        return self

    @model_validator(mode="after")
    def validate_dates(self) -> Self:
        """Validate date logic."""
        if self.expected_delivery < self.created_date:
            raise ValueError("Expected delivery cannot be before creation date")
        return self
