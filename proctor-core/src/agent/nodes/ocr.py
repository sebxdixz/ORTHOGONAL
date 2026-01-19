"""OCRNode - Extracts structured data from documents."""

from src.agent.state import ProctorState, ProctorStatus, update_timestamp, add_message
from src.core.logging import get_logger
from src.core.exceptions import OCRExtractionError
from src.tools.ocr_processor import MockOCRProcessor

logger = get_logger(__name__)


async def ocr_node(state: ProctorState) -> ProctorState:
    """
    OCR node: Extracts structured invoice data from documents.

    This node is responsible for:
    - Processing PDF/image documents
    - Extracting structured invoice data
    - Converting to InvoiceModel

    Args:
        state: Current ProctorState

    Returns:
        Updated ProctorState with invoice_data populated
    """
    logger.info(
        "node_entered",
        node="ocr_node",
        trace_id=state.get("trace_id"),
    )

    raw_input = state.get("raw_input", {})
    input_type = raw_input.get("type", "unknown")
    messages = add_message(state, "OCRNode: Starting document extraction...")

    try:
        if input_type == "direct":
            # Direct invoice data - no OCR needed
            invoice_data = raw_input.get("invoice_data", {})
            messages = add_message(state, "OCRNode: Using direct invoice data (no OCR)")
            
        else:
            # Use OCR processor
            ocr = MockOCRProcessor()
            
            invoice_key = raw_input.get("invoice_key")
            pdf_path = raw_input.get("pdf_path")
            
            invoice_model = await ocr.extract_from_pdf(
                pdf_path=pdf_path,
                invoice_key=invoice_key,
            )
            
            # Convert to dict for state storage
            invoice_data = invoice_model.model_dump(mode="json")
            
            messages = add_message(
                state,
                f"OCRNode: Extracted invoice {invoice_model.invoice_number} "
                f"with {len(invoice_model.line_items)} line items"
            )

        logger.info(
            "ocr_extraction_success",
            node="ocr_node",
            trace_id=state.get("trace_id"),
            invoice_number=invoice_data.get("invoice_number"),
        )

        return ProctorState(
            **state,
            invoice_data=invoice_data,
            timestamps=update_timestamp(state, "ocr_node"),
            messages=messages,
        )

    except OCRExtractionError as e:
        logger.error(
            "ocr_extraction_error",
            node="ocr_node",
            trace_id=state.get("trace_id"),
            error=str(e),
        )
        return ProctorState(
            **state,
            current_status=ProctorStatus.ERROR.value,
            error_context={
                "node": "ocr_node",
                "error": str(e),
                "error_type": "OCRExtractionError",
            },
            timestamps=update_timestamp(state, "ocr_node"),
            messages=add_message(state, f"OCRNode: ERROR - {e.message}"),
        )

    except Exception as e:
        logger.exception(
            "ocr_unexpected_error",
            node="ocr_node",
            trace_id=state.get("trace_id"),
        )
        return ProctorState(
            **state,
            current_status=ProctorStatus.ERROR.value,
            error_context={
                "node": "ocr_node",
                "error": str(e),
                "error_type": type(e).__name__,
            },
            timestamps=update_timestamp(state, "ocr_node"),
            messages=add_message(state, f"OCRNode: UNEXPECTED ERROR - {str(e)}"),
        )
