"""PROCTOR orchestration service."""

import time
from datetime import datetime, timezone
from typing import Any

import structlog

from app.models.tenant import TenantConfig
from app.models.responses import (
    ProcessingResult,
    InvoiceSummary,
    PurchaseOrderSummary,
    DiscrepancySummary,
)
from app.core.security import generate_trace_id
from app.adapters.factory import ConnectorFactory


logger = structlog.get_logger(__name__)


class ProctorService:
    """
    Service that orchestrates PROCTOR agent execution.
    
    Responsibilities:
    - Create agent graph with tenant config
    - Process invoices through the agent
    - Handle human-in-the-loop decisions
    - Track processing state
    """
    
    def __init__(self):
        """Initialize PROCTOR service."""
        # In-memory state storage (use Redis in production)
        self._processing_state: dict[str, dict[str, Any]] = {}
    
    async def process_invoice(
        self,
        file_content: bytes,
        file_name: str,
        file_type: str,
        tenant_config: TenantConfig,
        po_reference: str | None = None,
        metadata: dict | None = None,
    ) -> tuple[str, ProcessingResult]:
        """
        Process an invoice through the PROCTOR agent.
        
        Args:
            file_content: Raw file bytes
            file_name: Original file name
            file_type: MIME type
            tenant_config: Tenant configuration
            po_reference: Optional PO reference
            metadata: Additional metadata
            
        Returns:
            Tuple of (trace_id, ProcessingResult)
        """
        trace_id = generate_trace_id()
        start_time = time.perf_counter()
        
        logger.info(
            "processing_started",
            trace_id=trace_id,
            file_name=file_name,
            file_type=file_type,
            tenant_id=tenant_config.tenant_id,
        )
        
        structlog.contextvars.bind_contextvars(trace_id=trace_id)
        
        try:
            # Import agent components
            from src.agent.state import create_initial_state, ProctorState
            from src.agent.graph import create_proctor_graph
            
            # Create initial state with tenant config
            initial_state = create_initial_state(
                raw_input={
                    "type": "invoice_key",  # Using mock for now
                    "invoice_key": self._select_invoice_key(file_name),
                    "po_reference": po_reference,
                    "metadata": metadata,
                },
                trace_id=trace_id,
            )
            
            # Inject tenant config into state
            initial_state = ProctorState(
                **initial_state,
                tenant_config=tenant_config.model_dump(mode="json"),
            )
            
            # Create and run graph
            human_approval_enabled = tenant_config.get_feature("human_in_the_loop", True)
            graph = create_proctor_graph(enable_human_approval=human_approval_enabled)
            
            config = {"configurable": {"thread_id": trace_id}}
            result_state = await graph.ainvoke(initial_state, config)
            
            # Store state for potential human decision
            self._processing_state[trace_id] = {
                "state": result_state,
                "tenant_id": tenant_config.tenant_id,
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
            
            # Calculate processing time
            processing_time_ms = int((time.perf_counter() - start_time) * 1000)
            
            # Build response
            processing_result = self._build_result(result_state, processing_time_ms)
            
            logger.info(
                "processing_completed",
                trace_id=trace_id,
                decision=processing_result.decision,
                confidence=processing_result.confidence_score,
                discrepancy_count=len(processing_result.discrepancies),
                processing_time_ms=processing_time_ms,
            )
            
            return trace_id, processing_result
            
        except Exception as e:
            logger.exception("processing_failed", trace_id=trace_id, error=str(e))
            raise
    
    async def get_processing_status(
        self,
        trace_id: str,
        tenant_id: str,
    ) -> dict[str, Any] | None:
        """
        Get the status of a processing job.
        
        Args:
            trace_id: Processing trace ID
            tenant_id: Tenant ID (for authorization)
            
        Returns:
            Processing state if found and authorized
        """
        stored = self._processing_state.get(trace_id)
        
        if not stored:
            return None
        
        # Verify tenant owns this trace
        if stored.get("tenant_id") != tenant_id:
            logger.warning(
                "unauthorized_status_access",
                trace_id=trace_id,
                requested_by=tenant_id,
                owned_by=stored.get("tenant_id"),
            )
            return None
        
        return stored
    
    async def submit_decision(
        self,
        trace_id: str,
        tenant_id: str,
        decision: str,
        reason: str | None = None,
        approved_by: str | None = None,
    ) -> ProcessingResult | None:
        """
        Submit a human decision for a pending invoice.
        
        Args:
            trace_id: Processing trace ID
            tenant_id: Tenant ID
            decision: Decision (approve, reject, claim)
            reason: Reason for decision
            approved_by: Approver identifier
            
        Returns:
            Updated ProcessingResult
        """
        stored = self._processing_state.get(trace_id)
        
        if not stored:
            logger.warning("decision_trace_not_found", trace_id=trace_id)
            return None
        
        if stored.get("tenant_id") != tenant_id:
            logger.warning("unauthorized_decision", trace_id=trace_id)
            return None
        
        logger.info(
            "human_decision_received",
            trace_id=trace_id,
            decision=decision,
            approved_by=approved_by,
        )
        
        try:
            from src.agent.state import ProctorState
            from src.agent.graph import create_proctor_graph
            
            # Get stored state
            previous_state = stored["state"]
            
            # Inject decision
            updated_state = ProctorState(
                **previous_state,
                human_decision=decision,
            )
            
            # Resume graph execution
            graph = create_proctor_graph(enable_human_approval=False)
            config = {"configurable": {"thread_id": trace_id}}
            
            result_state = await graph.ainvoke(updated_state, config)
            
            # Update stored state
            self._processing_state[trace_id]["state"] = result_state
            self._processing_state[trace_id]["decision"] = decision
            self._processing_state[trace_id]["decided_at"] = datetime.now(timezone.utc).isoformat()
            
            return self._build_result(result_state)
            
        except Exception as e:
            logger.exception("decision_processing_failed", trace_id=trace_id)
            raise
    
    def _select_invoice_key(self, file_name: str) -> str:
        """Select mock invoice based on file name (for testing)."""
        file_lower = file_name.lower()
        
        if "error" in file_lower or "discrepancy" in file_lower:
            return "invoice_with_discrepancies"
        elif "missing" in file_lower or "unknown" in file_lower:
            return "invoice_missing_sku"
        else:
            return "invoice_normal"
    
    def _build_result(
        self,
        state: dict,
        processing_time_ms: int | None = None,
    ) -> ProcessingResult:
        """Build ProcessingResult from agent state."""
        
        # Determine decision
        final_action = state.get("final_action")
        human_required = state.get("human_approval_required", False)
        
        if final_action == "auto_approved":
            decision = "auto_approved"
        elif final_action == "human_approved":
            decision = "human_approved"
        elif final_action == "rejected":
            decision = "rejected"
        elif final_action == "claim_sent":
            decision = "claim_sent"
        elif final_action == "info_request_sent":
            decision = "info_required"
        elif human_required:
            decision = "human_review_required"
        else:
            decision = "auto_approved"
        
        # Build invoice summary
        invoice_data = state.get("invoice_data", {})
        invoice_summary = None
        if invoice_data:
            invoice_summary = InvoiceSummary(
                invoice_number=invoice_data.get("invoice_number", "UNKNOWN"),
                vendor_name=invoice_data.get("vendor_name", "UNKNOWN"),
                total=str(invoice_data.get("total", "0")),
                currency=invoice_data.get("currency", "USD"),
                line_items_count=len(invoice_data.get("line_items", [])),
            )
        
        # Build PO summary
        po_data = state.get("purchase_order_data", {})
        po_summary = None
        if po_data:
            po_summary = PurchaseOrderSummary(
                po_number=po_data.get("po_number", "UNKNOWN"),
                matched=True,
                total=str(po_data.get("total_amount", "0")),
            )
        
        # Build discrepancy summaries
        discrepancies = []
        for disc in state.get("discrepancies", []):
            if isinstance(disc, dict):
                discrepancies.append(DiscrepancySummary(
                    type=disc.get("type", "unknown"),
                    severity=disc.get("severity", "medium"),
                    field=disc.get("field", "unknown"),
                    expected=str(disc.get("expected_value", "")),
                    actual=str(disc.get("actual_value", "")),
                    difference=disc.get("formatted_difference"),
                ))
            else:
                # It's a DiscrepancyModel object
                discrepancies.append(DiscrepancySummary(
                    type=disc.type.value if hasattr(disc.type, "value") else str(disc.type),
                    severity=disc.severity.value if hasattr(disc.severity, "value") else str(disc.severity),
                    field=disc.field,
                    expected=disc.expected_value,
                    actual=disc.actual_value,
                    difference=disc.formatted_difference,
                ))
        
        return ProcessingResult(
            decision=decision,
            confidence_score=state.get("confidence_score", 0.0),
            invoice=invoice_summary,
            purchase_order=po_summary,
            discrepancies=discrepancies,
            processing_time_ms=processing_time_ms,
        )
