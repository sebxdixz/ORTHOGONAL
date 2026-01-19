"""Invoice data models with strict validation."""

from datetime import date
from decimal import Decimal
from typing import Self

from pydantic import BaseModel, Field, field_validator, model_validator


class InvoiceLineItem(BaseModel):
    """Single line item in an invoice."""

    model_config = {"strict": True}

    sku: str = Field(..., min_length=1, max_length=50, description="Product SKU")
    description: str = Field(..., min_length=1, max_length=500)
    quantity: int = Field(..., gt=0, description="Quantity must be positive")
    unit_price: Decimal = Field(..., ge=0, decimal_places=2)
    total: Decimal = Field(..., ge=0, decimal_places=2)

    @model_validator(mode="after")
    def validate_line_total(self) -> Self:
        """Ensure total equals quantity * unit_price."""
        expected = Decimal(str(self.quantity)) * self.unit_price
        tolerance = Decimal("0.01")
        if abs(self.total - expected) > tolerance:
            raise ValueError(
                f"Line total mismatch: {self.total} != {self.quantity} × {self.unit_price} = {expected}"
            )
        return self


class InvoiceModel(BaseModel):
    """Complete invoice document model."""

    model_config = {"strict": True}

    invoice_number: str = Field(
        ...,
        pattern=r"^[A-Z]{2,4}-?\d{4,12}$",
        description="Invoice number (e.g., INV-123456, FAC-20240001)",
    )
    vendor_id: str = Field(..., min_length=1, max_length=50)
    vendor_name: str = Field(..., min_length=1, max_length=200)
    vendor_email: str | None = Field(default=None)

    issue_date: date
    due_date: date
    currency: str = Field(..., pattern=r"^[A-Z]{3}$", description="ISO 4217 currency code")

    line_items: list[InvoiceLineItem] = Field(..., min_length=1)

    subtotal: Decimal = Field(..., ge=0, decimal_places=2)
    tax_rate: Decimal = Field(default=Decimal("0.00"), ge=0, le=1)
    tax: Decimal = Field(..., ge=0, decimal_places=2)
    total: Decimal = Field(..., ge=0, decimal_places=2)

    po_reference: str | None = Field(
        default=None,
        description="Reference to Purchase Order if available",
    )
    notes: str | None = Field(default=None, max_length=2000)

    @field_validator("due_date")
    @classmethod
    def due_date_not_before_issue(cls, v: date, info) -> date:
        """Ensure due date is not before issue date."""
        issue_date = info.data.get("issue_date")
        if issue_date and v < issue_date:
            raise ValueError("Due date cannot be before issue date")
        return v

    @property
    def computed_subtotal(self) -> Decimal:
        """Calculate subtotal from line items."""
        return sum(item.total for item in self.line_items)

    @property
    def computed_total(self) -> Decimal:
        """Calculate total from subtotal + tax."""
        return self.subtotal + self.tax

    @model_validator(mode="after")
    def validate_totals(self) -> Self:
        """Validate that totals are consistent."""
        tolerance = Decimal("0.01")

        # Check subtotal matches sum of line items
        computed_sub = self.computed_subtotal
        if abs(self.subtotal - computed_sub) > tolerance:
            raise ValueError(
                f"Subtotal mismatch: declared {self.subtotal} != computed {computed_sub}"
            )

        # Check total = subtotal + tax
        computed_tot = self.computed_total
        if abs(self.total - computed_tot) > tolerance:
            raise ValueError(
                f"Total mismatch: declared {self.total} != subtotal {self.subtotal} + tax {self.tax}"
            )

        return self

    def get_skus(self) -> list[str]:
        """Get list of all SKUs in the invoice."""
        return [item.sku for item in self.line_items]

    def get_line_by_sku(self, sku: str) -> InvoiceLineItem | None:
        """Find a line item by SKU."""
        for item in self.line_items:
            if item.sku == sku:
                return item
        return None
