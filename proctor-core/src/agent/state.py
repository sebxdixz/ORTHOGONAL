"""ProctorState definition for LangGraph."""

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Literal, TypedDict
from uuid import uuid4

from src.models.discrepancy import DiscrepancyModel


class ProctorStatus(str, Enum):
    """Possible states of the PROCTOR agent."""

    PENDING = "pending"
    PROCESSING = "processing"
    AWAITING_APPROVAL = "awaiting_approval"
    APPROVED = "approved"
    REJECTED = "rejected"
    INFO_REQUESTED = "info_requested"
    ERROR = "error"


class ProctorState(TypedDict, total=False):
    """
    State schema for the PROCTOR agent.

    This TypedDict defines all possible state fields that flow through
    the LangGraph StateGraph.
    """

    # === INPUT DATA ===
    raw_input: dict[str, Any]
    invoice_data: dict[str, Any] | None
    purchase_order_data: dict[str, Any] | None

    # === PROCESSING RESULTS ===
    discrepancies: list[DiscrepancyModel]
    confidence_score: float

    # === CONTROL FLAGS ===
    human_approval_required: bool
    human_decision: Literal["approve", "reject", "claim", "info_request"] | None
    current_status: str

    # === METADATA ===
    trace_id: str
    timestamps: dict[str, str]
    error_context: dict[str, Any] | None
    messages: list[str]

    # === TENANT CONTEXT (Injected by API) ===
    tenant_config: dict[str, Any] | None

    # === OUTPUT ===
    final_action: Literal[
        "auto_approved",
        "human_approved",
        "claim_sent",
        "info_request_sent",
        "rejected",
    ] | None
    notification_sent: bool


def create_initial_state(
    raw_input: dict[str, Any] | None = None,
    trace_id: str | None = None,
) -> ProctorState:
    """
    Create a new initial state for the PROCTOR agent.

    Args:
        raw_input: Initial input data (PDF path, email content, etc.)
        trace_id: Optional trace ID for correlation (generated if not provided)

    Returns:
        Initialized ProctorState
    """
    now = datetime.now(timezone.utc).isoformat()
    tid = trace_id or str(uuid4())

    return ProctorState(
        raw_input=raw_input or {},
        invoice_data=None,
        purchase_order_data=None,
        discrepancies=[],
        confidence_score=0.0,
        human_approval_required=False,
        human_decision=None,
        current_status=ProctorStatus.PENDING.value,
        trace_id=tid,
        timestamps={"created": now},
        error_context=None,
        messages=[],
        tenant_config=None,
        final_action=None,
        notification_sent=False,
    )


def update_timestamp(state: ProctorState, node_name: str) -> dict[str, str]:
    """
    Update timestamps dict with current node timestamp.

    Args:
        state: Current state
        node_name: Name of the node being executed

    Returns:
        Updated timestamps dictionary
    """
    timestamps = dict(state.get("timestamps", {}))
    timestamps[node_name] = datetime.now(timezone.utc).isoformat()
    return timestamps


def add_message(state: ProctorState, message: str) -> list[str]:
    """
    Add a message to the state's message list.

    Args:
        state: Current state
        message: Message to add

    Returns:
        Updated messages list
    """
    messages = list(state.get("messages", []))
    messages.append(f"[{datetime.now(timezone.utc).strftime('%H:%M:%S')}] {message}")
    return messages
