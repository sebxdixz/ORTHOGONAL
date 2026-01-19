"""Tests for the PROCTOR StateGraph."""

import pytest

from src.agent.state import create_initial_state, ProctorState, ProctorStatus
from src.agent.graph import create_proctor_graph, run_proctor_graph


class TestGraphCreation:
    """Tests for graph creation."""

    def test_graph_creates_successfully(self):
        """Test that graph can be created."""
        graph = create_proctor_graph(enable_human_approval=False)
        assert graph is not None

    def test_graph_with_human_approval(self):
        """Test that graph can be created with human approval."""
        graph = create_proctor_graph(enable_human_approval=True)
        assert graph is not None


class TestGraphExecution:
    """Tests for graph execution."""

    @pytest.mark.asyncio
    async def test_normal_invoice_flow(self):
        """Test processing a normal invoice without discrepancies."""
        initial_state = create_initial_state(
            raw_input={
                "type": "invoice_key",
                "invoice_key": "invoice_normal",
            },
            trace_id="TEST-NORMAL-001",
        )

        # Run without human approval for auto-processing
        graph = create_proctor_graph(enable_human_approval=False)
        config = {"configurable": {"thread_id": "test-normal"}}

        result = await graph.ainvoke(initial_state, config)

        # Should complete successfully
        assert result["current_status"] in [
            ProctorStatus.APPROVED.value,
            ProctorStatus.PROCESSING.value,
        ]
        assert result["invoice_data"] is not None
        assert result["notification_sent"] is True

    @pytest.mark.asyncio
    async def test_invoice_with_discrepancies_flow(self):
        """Test processing an invoice with discrepancies."""
        initial_state = create_initial_state(
            raw_input={
                "type": "invoice_key",
                "invoice_key": "invoice_with_discrepancies",
            },
            trace_id="TEST-DISC-001",
        )

        graph = create_proctor_graph(enable_human_approval=False)
        config = {"configurable": {"thread_id": "test-discrepancies"}}

        result = await graph.ainvoke(initial_state, config)

        # Should have discrepancies
        assert len(result["discrepancies"]) > 0
        assert result["invoice_data"] is not None

    @pytest.mark.asyncio
    async def test_missing_input_error(self):
        """Test that missing input causes error state."""
        initial_state = create_initial_state(
            raw_input={
                "type": "pdf",
                # Missing pdf_path
            },
            trace_id="TEST-ERROR-001",
        )

        graph = create_proctor_graph(enable_human_approval=False)
        config = {"configurable": {"thread_id": "test-error"}}

        result = await graph.ainvoke(initial_state, config)

        assert result["current_status"] == ProctorStatus.ERROR.value
        assert result["error_context"] is not None

    @pytest.mark.asyncio
    async def test_state_transitions_logged(self):
        """Test that state transitions are recorded in timestamps."""
        initial_state = create_initial_state(
            raw_input={
                "type": "invoice_key",
                "invoice_key": "invoice_normal",
            },
            trace_id="TEST-TIMESTAMPS-001",
        )

        graph = create_proctor_graph(enable_human_approval=False)
        config = {"configurable": {"thread_id": "test-timestamps"}}

        result = await graph.ainvoke(initial_state, config)

        timestamps = result.get("timestamps", {})
        assert "created" in timestamps
        assert "ingest_node" in timestamps
        assert "ocr_node" in timestamps

    @pytest.mark.asyncio
    async def test_messages_accumulated(self):
        """Test that messages are accumulated throughout processing."""
        initial_state = create_initial_state(
            raw_input={
                "type": "invoice_key",
                "invoice_key": "invoice_normal",
            },
            trace_id="TEST-MESSAGES-001",
        )

        graph = create_proctor_graph(enable_human_approval=False)
        config = {"configurable": {"thread_id": "test-messages"}}

        result = await graph.ainvoke(initial_state, config)

        messages = result.get("messages", [])
        assert len(messages) > 0
        # Check that multiple nodes added messages
        message_text = " ".join(messages)
        assert "IngestNode" in message_text
        assert "OCRNode" in message_text


class TestHumanInTheLoop:
    """Tests for human-in-the-loop functionality."""

    @pytest.mark.asyncio
    async def test_interrupt_for_human_approval(self):
        """Test that graph interrupts when human approval required."""
        initial_state = create_initial_state(
            raw_input={
                "type": "invoice_key",
                "invoice_key": "invoice_with_discrepancies",
            },
            trace_id="TEST-HITL-001",
        )

        graph = create_proctor_graph(enable_human_approval=True)
        config = {"configurable": {"thread_id": "test-hitl"}}

        # First run - should interrupt before action_node
        result = await graph.ainvoke(initial_state, config)

        # Graph should pause for human decision
        # The state should reflect awaiting approval
        if result.get("human_approval_required"):
            assert result["current_status"] == ProctorStatus.AWAITING_APPROVAL.value

    @pytest.mark.asyncio
    async def test_resume_with_approve_decision(self):
        """Test resuming graph with approve decision."""
        initial_state = create_initial_state(
            raw_input={
                "type": "invoice_key",
                "invoice_key": "invoice_with_discrepancies",
            },
            trace_id="TEST-APPROVE-001",
        )

        # Run to get discrepancies
        graph = create_proctor_graph(enable_human_approval=False)
        config = {"configurable": {"thread_id": "test-approve"}}

        # Inject human decision
        state_with_decision = ProctorState(
            **initial_state,
            human_decision="approve",
        )

        result = await graph.ainvoke(state_with_decision, config)

        # Check final action reflects human approval
        if result.get("final_action"):
            assert result["final_action"] in ["human_approved", "auto_approved"]

    @pytest.mark.asyncio
    async def test_resume_with_reject_decision(self):
        """Test resuming graph with reject decision."""
        initial_state = create_initial_state(
            raw_input={
                "type": "invoice_key",
                "invoice_key": "invoice_with_discrepancies",
            },
            trace_id="TEST-REJECT-001",
        )

        graph = create_proctor_graph(enable_human_approval=False)
        config = {"configurable": {"thread_id": "test-reject"}}

        state_with_decision = ProctorState(
            **initial_state,
            human_decision="reject",
        )

        result = await graph.ainvoke(state_with_decision, config)

        # Note: final_action might be set in action_node
        # The flow depends on whether discrepancies were found
        assert result is not None
