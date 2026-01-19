"""ActionNode - Decides and executes actions based on analysis."""

from decimal import Decimal

from src.agent.state import ProctorState, ProctorStatus, update_timestamp, add_message
from src.core.config import settings
from src.core.logging import get_logger
from src.models.discrepancy import Severity

logger = get_logger(__name__)


async def action_node(state: ProctorState) -> ProctorState:
    """
    Action node: Decides and executes actions based on analysis.

    This node is responsible for:
    - Evaluating discrepancies and human decision
    - Deciding on final action (approve, reject, claim)
    - Preparing action execution context

    HUMAN-IN-THE-LOOP: This node has interrupt_before configured,
    so execution pauses here when human_approval_required is True.

    Args:
        state: Current ProctorState

    Returns:
        Updated ProctorState with final_action set
    """
    logger.info(
        "node_entered",
        node="action_node",
        trace_id=state.get("trace_id"),
        human_decision=state.get("human_decision"),
    )

    discrepancies = state.get("discrepancies", [])
    human_required = state.get("human_approval_required", False)
    human_decision = state.get("human_decision")
    confidence = state.get("confidence_score", 0.0)

    messages = add_message(state, "ActionNode: Evaluating action to take...")

    # If human decision was provided, use it
    if human_decision:
        messages = add_message(state, f"ActionNode: Human decision received: {human_decision}")

        if human_decision == "approve":
            final_action = "human_approved"
            new_status = ProctorStatus.APPROVED.value
            messages = add_message(state, "ActionNode: Invoice APPROVED by human")

        elif human_decision == "reject":
            final_action = "rejected"
            new_status = ProctorStatus.REJECTED.value
            messages = add_message(state, "ActionNode: Invoice REJECTED by human")

        elif human_decision == "claim":
            final_action = "claim_sent"
            new_status = ProctorStatus.PROCESSING.value
            messages = add_message(state, "ActionNode: CLAIM will be sent to vendor")

        elif human_decision == "info_request":
            final_action = "info_request_sent"
            new_status = ProctorStatus.INFO_REQUESTED.value
            messages = add_message(state, "ActionNode: Additional information requested")

        else:
            # Unknown decision
            logger.warning(
                "action_unknown_decision",
                trace_id=state.get("trace_id"),
                decision=human_decision,
            )
            final_action = None
            new_status = ProctorStatus.ERROR.value
            messages = add_message(state, f"ActionNode: ERROR - Unknown decision: {human_decision}")

    # No human decision - evaluate automatically
    elif not discrepancies:
        # No discrepancies - auto approve
        final_action = "auto_approved"
        new_status = ProctorStatus.APPROVED.value
        messages = add_message(state, "ActionNode: No discrepancies - AUTO APPROVED")

    elif not human_required:
        # Discrepancies exist but below threshold - evaluate for auto-approval
        total_difference = sum(
            abs(d.difference) for d in discrepancies if d.difference is not None
        )
        critical_count = sum(1 for d in discrepancies if d.severity == Severity.CRITICAL)
        high_count = sum(1 for d in discrepancies if d.severity == Severity.HIGH)

        if critical_count > 0:
            # Critical issues - need human review
            final_action = None
            new_status = ProctorStatus.AWAITING_APPROVAL.value
            messages = add_message(
                state,
                f"ActionNode: {critical_count} critical issues found - awaiting human approval"
            )

        elif total_difference <= settings.auto_approve_limit and high_count == 0:
            # Within auto-approve limits
            final_action = "auto_approved"
            new_status = ProctorStatus.APPROVED.value
            messages = add_message(
                state,
                f"ActionNode: Total difference ${total_difference} within limit - AUTO APPROVED"
            )

        else:
            # Above threshold but not critical - await human decision
            final_action = None
            new_status = ProctorStatus.AWAITING_APPROVAL.value
            messages = add_message(
                state,
                f"ActionNode: Total difference ${total_difference} exceeds auto-approve limit - awaiting human"
            )

    else:
        # Human approval required but no decision yet
        # This state occurs when graph is resumed after interrupt
        final_action = None
        new_status = ProctorStatus.AWAITING_APPROVAL.value
        messages = add_message(state, "ActionNode: Awaiting human decision...")

    logger.info(
        "action_decided",
        node="action_node",
        trace_id=state.get("trace_id"),
        final_action=final_action,
        new_status=new_status,
    )

    return ProctorState(
        **state,
        final_action=final_action,
        current_status=new_status,
        timestamps=update_timestamp(state, "action_node"),
        messages=messages,
    )
