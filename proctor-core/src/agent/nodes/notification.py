"""NotificationNode - Sends notifications and reports."""

from src.agent.state import ProctorState, ProctorStatus, update_timestamp, add_message
from src.core.logging import get_logger
from src.tools.email_client import MockEmailClient

logger = get_logger(__name__)


async def notification_node(state: ProctorState) -> ProctorState:
    """
    Notification node: Sends notifications and completion reports.

    This node is responsible for:
    - Sending approval request emails (if awaiting)
    - Sending claim emails to vendors
    - Sending completion reports to stakeholders

    Args:
        state: Current ProctorState

    Returns:
        Updated ProctorState with notification_sent=True
    """
    logger.info(
        "node_entered",
        node="notification_node",
        trace_id=state.get("trace_id"),
        final_action=state.get("final_action"),
    )

    final_action = state.get("final_action")
    invoice_data = state.get("invoice_data", {})
    discrepancies = state.get("discrepancies", [])
    trace_id = state.get("trace_id", "UNKNOWN")

    invoice_number = invoice_data.get("invoice_number", "UNKNOWN")
    vendor_email = invoice_data.get("vendor_email", "vendor@example.com")
    po_reference = invoice_data.get("po_reference", "N/A")

    messages = add_message(state, "NotificationNode: Preparing notifications...")

    email_client = MockEmailClient()

    try:
        if final_action == "auto_approved":
            # Send auto-approval notification
            await email_client.send_completion_report(
                to="procurement@orthogonal.io",
                invoice_number=invoice_number,
                action_taken="Auto-Approved",
                trace_id=trace_id,
                details={
                    "confidence_score": f"{state.get('confidence_score', 0):.2%}",
                    "discrepancy_count": len(discrepancies),
                },
            )
            messages = add_message(state, "NotificationNode: Auto-approval notification sent")

        elif final_action == "human_approved":
            # Send human approval confirmation
            await email_client.send_completion_report(
                to="procurement@orthogonal.io",
                invoice_number=invoice_number,
                action_taken="Approved by Human",
                trace_id=trace_id,
                details={
                    "discrepancy_count": len(discrepancies),
                    "approved_despite_discrepancies": len(discrepancies) > 0,
                },
            )
            messages = add_message(state, "NotificationNode: Human approval confirmation sent")

        elif final_action == "rejected":
            # Send rejection notification
            await email_client.send_completion_report(
                to="procurement@orthogonal.io",
                invoice_number=invoice_number,
                action_taken="Rejected",
                trace_id=trace_id,
                details={
                    "discrepancy_count": len(discrepancies),
                    "discrepancy_types": [d.type.value for d in discrepancies],
                },
            )
            messages = add_message(state, "NotificationNode: Rejection notification sent")

        elif final_action == "claim_sent":
            # Send claim to vendor
            await email_client.send_claim(
                vendor_email=vendor_email,
                invoice_number=invoice_number,
                po_number=po_reference,
                discrepancies=discrepancies,
                trace_id=trace_id,
            )
            # Also notify internal team
            await email_client.send_completion_report(
                to="procurement@orthogonal.io",
                invoice_number=invoice_number,
                action_taken="Claim Sent to Vendor",
                trace_id=trace_id,
                details={
                    "vendor_email": vendor_email,
                    "discrepancy_count": len(discrepancies),
                },
            )
            messages = add_message(state, f"NotificationNode: Claim sent to vendor at {vendor_email}")

        elif final_action == "info_request_sent":
            # Send info request
            await email_client.send_notification(
                to="procurement@orthogonal.io",
                subject=f"[PROCTOR] Information Required - Invoice {invoice_number}",
                body=f"""
Additional information is required to process Invoice {invoice_number}.

Trace ID: {trace_id}
Error Context: {state.get('error_context', {})}

Please provide the missing information to continue processing.
""",
            )
            messages = add_message(state, "NotificationNode: Information request sent")

        else:
            # No action to notify about - might be awaiting approval
            logger.warning(
                "notification_no_action",
                trace_id=trace_id,
                final_action=final_action,
            )
            messages = add_message(
                state,
                f"NotificationNode: No notification sent (action: {final_action})"
            )

        logger.info(
            "notifications_sent",
            node="notification_node",
            trace_id=trace_id,
            emails_sent=email_client.get_sent_count(),
        )

        # Determine final status
        if final_action in ["auto_approved", "human_approved"]:
            final_status = ProctorStatus.APPROVED.value
        elif final_action == "rejected":
            final_status = ProctorStatus.REJECTED.value
        elif final_action == "info_request_sent":
            final_status = ProctorStatus.INFO_REQUESTED.value
        else:
            final_status = state.get("current_status", ProctorStatus.PROCESSING.value)

        return ProctorState(
            **state,
            notification_sent=True,
            current_status=final_status,
            timestamps=update_timestamp(state, "notification_node"),
            messages=add_message(state, "NotificationNode: Processing complete"),
        )

    except Exception as e:
        logger.exception(
            "notification_error",
            node="notification_node",
            trace_id=trace_id,
        )
        return ProctorState(
            **state,
            notification_sent=False,
            error_context={
                "node": "notification_node",
                "error": str(e),
                "error_type": type(e).__name__,
            },
            timestamps=update_timestamp(state, "notification_node"),
            messages=add_message(state, f"NotificationNode: ERROR - {str(e)}"),
        )
