"""IngestNode - Receives and validates initial inputs."""

from src.agent.state import ProctorState, ProctorStatus, update_timestamp, add_message
from src.core.logging import get_logger

logger = get_logger(__name__)


async def ingest_node(state: ProctorState) -> ProctorState:
    """
    Ingest node: Receives and validates initial inputs.

    This node is responsible for:
    - Validating that required input fields are present
    - Extracting key information from raw input
    - Setting up the processing context

    Args:
        state: Current ProctorState

    Returns:
        Updated ProctorState
    """
    logger.info(
        "node_entered",
        node="ingest_node",
        trace_id=state.get("trace_id"),
    )

    raw_input = state.get("raw_input", {})
    messages = add_message(state, "IngestNode: Processing input...")

    # Validate required input fields
    input_type = raw_input.get("type", "unknown")
    
    if input_type == "pdf":
        pdf_path = raw_input.get("pdf_path")
        if not pdf_path:
            logger.warning("ingest_missing_pdf_path", trace_id=state.get("trace_id"))
            return ProctorState(
                **state,
                current_status=ProctorStatus.ERROR.value,
                error_context={
                    "node": "ingest_node",
                    "error": "Missing pdf_path in raw_input",
                    "required_fields": ["pdf_path"],
                },
                timestamps=update_timestamp(state, "ingest_node"),
                messages=add_message(state, "IngestNode: ERROR - Missing PDF path"),
            )
        messages = add_message(state, f"IngestNode: PDF path received: {pdf_path}")

    elif input_type == "invoice_key":
        # For testing with mock data
        invoice_key = raw_input.get("invoice_key")
        if not invoice_key:
            invoice_key = "invoice_normal"  # Default
        messages = add_message(state, f"IngestNode: Using mock invoice: {invoice_key}")

    elif input_type == "direct":
        # Direct invoice data provided
        if not raw_input.get("invoice_data"):
            logger.warning("ingest_missing_invoice_data", trace_id=state.get("trace_id"))
            return ProctorState(
                **state,
                current_status=ProctorStatus.ERROR.value,
                error_context={
                    "node": "ingest_node",
                    "error": "Missing invoice_data in raw_input",
                },
                timestamps=update_timestamp(state, "ingest_node"),
                messages=add_message(state, "IngestNode: ERROR - Missing invoice data"),
            )
        messages = add_message(state, "IngestNode: Direct invoice data received")

    else:
        # Unknown input type - attempt to proceed anyway
        logger.warning(
            "ingest_unknown_input_type",
            input_type=input_type,
            trace_id=state.get("trace_id"),
        )
        messages = add_message(state, f"IngestNode: Unknown input type '{input_type}', attempting to proceed")

    logger.info(
        "node_completed",
        node="ingest_node",
        trace_id=state.get("trace_id"),
        input_type=input_type,
    )

    return ProctorState(
        **state,
        current_status=ProctorStatus.PROCESSING.value,
        timestamps=update_timestamp(state, "ingest_node"),
        messages=messages,
    )
