"""Custom validators for PROCTOR data."""

from typing import Any

from pydantic import ValidationError as PydanticValidationError

from src.core.exceptions import ValidationError
from src.models.invoice import InvoiceModel
from src.models.purchase_order import PurchaseOrderModel


def validate_invoice_data(data: dict[str, Any]) -> InvoiceModel:
    """
    Validate invoice data against InvoiceModel schema.

    Args:
        data: Dictionary containing invoice data

    Returns:
        Validated InvoiceModel instance

    Raises:
        ValidationError: If validation fails
    """
    try:
        return InvoiceModel.model_validate(data)
    except PydanticValidationError as e:
        raise ValidationError(
            message="Invoice data validation failed",
            field="invoice_data",
            details={"errors": e.errors()},
        ) from e


def validate_po_data(data: dict[str, Any]) -> PurchaseOrderModel:
    """
    Validate purchase order data against PurchaseOrderModel schema.

    Args:
        data: Dictionary containing PO data

    Returns:
        Validated PurchaseOrderModel instance

    Raises:
        ValidationError: If validation fails
    """
    try:
        return PurchaseOrderModel.model_validate(data)
    except PydanticValidationError as e:
        raise ValidationError(
            message="Purchase order data validation failed",
            field="purchase_order_data",
            details={"errors": e.errors()},
        ) from e
