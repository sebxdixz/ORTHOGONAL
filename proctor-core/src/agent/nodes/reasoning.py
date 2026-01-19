"""ReasoningNode - Compares Invoice vs PO and detects discrepancies."""

from decimal import Decimal

from src.agent.state import ProctorState, ProctorStatus, update_timestamp, add_message
from src.core.config import settings
from src.core.logging import get_logger
from src.core.exceptions import ERPConnectionError
from src.models.discrepancy import (
    DiscrepancyModel,
    DiscrepancyType,
    Severity,
    calculate_severity,
)
from src.models.invoice import InvoiceModel, InvoiceLineItem
from src.models.purchase_order import PurchaseOrderModel, PurchaseOrderLineItem
from src.tools.erp_client import MockERPClient

logger = get_logger(__name__)


def compare_line_items(
    invoice_item: InvoiceLineItem,
    po_item: PurchaseOrderLineItem,
    threshold: float,
) -> list[DiscrepancyModel]:
    """Compare a single line item between invoice and PO."""
    discrepancies: list[DiscrepancyModel] = []

    # Check quantity
    if invoice_item.quantity != po_item.quantity_ordered:
        diff = invoice_item.quantity - po_item.quantity_ordered
        diff_pct = diff / po_item.quantity_ordered if po_item.quantity_ordered else 0

        discrepancies.append(
            DiscrepancyModel(
                type=DiscrepancyType.QUANTITY_MISMATCH,
                severity=calculate_severity(
                    DiscrepancyType.QUANTITY_MISMATCH,
                    difference_percentage=diff_pct,
                ),
                field="quantity",
                sku=invoice_item.sku,
                expected_value=str(po_item.quantity_ordered),
                actual_value=str(invoice_item.quantity),
                difference=Decimal(str(diff)),
                difference_percentage=diff_pct * 100,
                requires_human_review=abs(diff_pct) > threshold,
            )
        )

    # Check unit price
    price_diff = invoice_item.unit_price - po_item.unit_price
    if price_diff != Decimal("0"):
        price_diff_pct = float(price_diff / po_item.unit_price) if po_item.unit_price else 0

        discrepancies.append(
            DiscrepancyModel(
                type=DiscrepancyType.PRICE_MISMATCH,
                severity=calculate_severity(
                    DiscrepancyType.PRICE_MISMATCH,
                    difference_percentage=price_diff_pct,
                    difference_amount=price_diff,
                ),
                field="unit_price",
                sku=invoice_item.sku,
                expected_value=str(po_item.unit_price),
                actual_value=str(invoice_item.unit_price),
                difference=price_diff,
                difference_percentage=price_diff_pct * 100,
                requires_human_review=abs(price_diff_pct) > threshold,
            )
        )

    return discrepancies


async def reasoning_node(state: ProctorState) -> ProctorState:
    """
    Reasoning node: Compares Invoice vs Purchase Order and detects discrepancies.

    This node is responsible for:
    - Fetching the related Purchase Order from ERP
    - Comparing all fields between Invoice and PO
    - Detecting and categorizing discrepancies
    - Calculating confidence score
    - Determining if human approval is required

    Args:
        state: Current ProctorState

    Returns:
        Updated ProctorState with discrepancies populated
    """
    logger.info(
        "node_entered",
        node="reasoning_node",
        trace_id=state.get("trace_id"),
    )

    invoice_data = state.get("invoice_data")
    if not invoice_data:
        return ProctorState(
            **state,
            current_status=ProctorStatus.ERROR.value,
            error_context={
                "node": "reasoning_node",
                "error": "No invoice data available for comparison",
            },
            timestamps=update_timestamp(state, "reasoning_node"),
            messages=add_message(state, "ReasoningNode: ERROR - No invoice data"),
        )

    messages = add_message(state, "ReasoningNode: Starting comparison analysis...")
    discrepancies: list[DiscrepancyModel] = []

    try:
        # Reconstruct InvoiceModel from dict
        invoice = InvoiceModel.model_validate(invoice_data)

        # Get PO reference
        po_reference = invoice.po_reference
        if not po_reference:
            # Try to find PO by other means or flag as missing
            messages = add_message(state, "ReasoningNode: WARNING - No PO reference in invoice")
            return ProctorState(
                **state,
                current_status=ProctorStatus.INFO_REQUESTED.value,
                error_context={
                    "node": "reasoning_node",
                    "error": "No PO reference found in invoice",
                    "missing_fields": ["po_reference"],
                },
                final_action="info_request_sent",
                timestamps=update_timestamp(state, "reasoning_node"),
                messages=add_message(state, "ReasoningNode: Requesting PO reference information"),
            )

        # Fetch PO from ERP
        erp = MockERPClient()
        po = await erp.get_purchase_order(po_reference)

        if po is None:
            messages = add_message(state, f"ReasoningNode: PO {po_reference} not found in ERP")
            discrepancies.append(
                DiscrepancyModel(
                    type=DiscrepancyType.SKU_NOT_FOUND,
                    severity=Severity.HIGH,
                    field="po_reference",
                    expected_value=po_reference,
                    actual_value="NOT_FOUND",
                    requires_human_review=True,
                    notes="Purchase Order not found in ERP system",
                )
            )
        else:
            messages = add_message(state, f"ReasoningNode: Found PO {po.po_number} from {po.vendor_name}")

            # Store PO data in state
            po_data = po.model_dump(mode="json")

            # Check vendor match
            if invoice.vendor_id != po.vendor_id:
                discrepancies.append(
                    DiscrepancyModel(
                        type=DiscrepancyType.VENDOR_MISMATCH,
                        severity=Severity.CRITICAL,
                        field="vendor_id",
                        expected_value=po.vendor_id,
                        actual_value=invoice.vendor_id,
                        requires_human_review=True,
                        notes="Vendor ID mismatch - potential fraud indicator",
                    )
                )

            # Check currency match
            if invoice.currency != po.currency:
                discrepancies.append(
                    DiscrepancyModel(
                        type=DiscrepancyType.CURRENCY_MISMATCH,
                        severity=Severity.HIGH,
                        field="currency",
                        expected_value=po.currency,
                        actual_value=invoice.currency,
                        requires_human_review=True,
                    )
                )

            # Compare line items
            threshold = settings.discrepancy_threshold
            invoice_skus = set(invoice.get_skus())
            po_skus = set(po.get_skus())

            # SKUs in invoice but not in PO
            for sku in invoice_skus - po_skus:
                inv_item = invoice.get_line_by_sku(sku)
                if inv_item:
                    discrepancies.append(
                        DiscrepancyModel(
                            type=DiscrepancyType.SKU_NOT_IN_PO,
                            severity=Severity.HIGH,
                            field="sku",
                            sku=sku,
                            expected_value="NOT_IN_PO",
                            actual_value=f"{sku} (qty: {inv_item.quantity})",
                            requires_human_review=True,
                            notes=f"SKU {sku} appears in invoice but not in PO",
                        )
                    )

            # Compare matching SKUs
            for sku in invoice_skus & po_skus:
                inv_item = invoice.get_line_by_sku(sku)
                po_item = po.get_line_by_sku(sku)
                if inv_item and po_item:
                    item_discrepancies = compare_line_items(inv_item, po_item, threshold)
                    discrepancies.extend(item_discrepancies)

            # Check total amount
            total_diff = invoice.total - po.total_amount
            if total_diff != Decimal("0"):
                diff_pct = float(total_diff / po.total_amount) if po.total_amount else 0
                discrepancies.append(
                    DiscrepancyModel(
                        type=DiscrepancyType.TOTAL_MISMATCH,
                        severity=calculate_severity(
                            DiscrepancyType.TOTAL_MISMATCH,
                            difference_percentage=diff_pct,
                            difference_amount=total_diff,
                        ),
                        field="total",
                        expected_value=str(po.total_amount),
                        actual_value=str(invoice.total),
                        difference=total_diff,
                        difference_percentage=diff_pct * 100,
                        requires_human_review=abs(total_diff) > settings.auto_approve_limit,
                    )
                )

            # Update state with PO data
            state = ProctorState(**state, purchase_order_data=po_data)

        # Calculate confidence score
        if not discrepancies:
            confidence = 1.0
        else:
            # Reduce confidence based on discrepancy severity
            severity_weights = {
                Severity.LOW: 0.05,
                Severity.MEDIUM: 0.15,
                Severity.HIGH: 0.30,
                Severity.CRITICAL: 0.50,
            }
            total_penalty = sum(
                severity_weights.get(d.severity, 0.1) for d in discrepancies
            )
            confidence = max(0.0, 1.0 - total_penalty)

        # Determine if human approval required
        human_required = any(d.requires_human_review for d in discrepancies)
        critical_found = any(d.severity == Severity.CRITICAL for d in discrepancies)

        if critical_found:
            human_required = True

        messages = add_message(
            state,
            f"ReasoningNode: Analysis complete. Found {len(discrepancies)} discrepancies. "
            f"Confidence: {confidence:.2%}. Human approval: {'required' if human_required else 'not required'}"
        )

        logger.info(
            "reasoning_complete",
            node="reasoning_node",
            trace_id=state.get("trace_id"),
            discrepancy_count=len(discrepancies),
            confidence=confidence,
            human_required=human_required,
        )

        new_status = (
            ProctorStatus.AWAITING_APPROVAL.value
            if human_required
            else ProctorStatus.PROCESSING.value
        )

        return ProctorState(
            **state,
            discrepancies=discrepancies,
            confidence_score=confidence,
            human_approval_required=human_required,
            current_status=new_status,
            timestamps=update_timestamp(state, "reasoning_node"),
            messages=messages,
        )

    except ERPConnectionError as e:
        logger.error(
            "erp_connection_error",
            node="reasoning_node",
            trace_id=state.get("trace_id"),
            error=str(e),
        )
        return ProctorState(
            **state,
            current_status=ProctorStatus.ERROR.value,
            error_context=e.to_dict(),
            timestamps=update_timestamp(state, "reasoning_node"),
            messages=add_message(state, f"ReasoningNode: ERP ERROR - {e.message}"),
        )

    except Exception as e:
        logger.exception(
            "reasoning_unexpected_error",
            node="reasoning_node",
            trace_id=state.get("trace_id"),
        )
        return ProctorState(
            **state,
            current_status=ProctorStatus.ERROR.value,
            error_context={
                "node": "reasoning_node",
                "error": str(e),
                "error_type": type(e).__name__,
            },
            timestamps=update_timestamp(state, "reasoning_node"),
            messages=add_message(state, f"ReasoningNode: UNEXPECTED ERROR - {str(e)}"),
        )
