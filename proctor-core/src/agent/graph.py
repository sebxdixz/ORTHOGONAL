"""LangGraph StateGraph definition for PROCTOR agent."""

from typing import Literal

from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver

from src.agent.state import ProctorState, ProctorStatus
from src.agent.nodes import (
    ingest_node,
    ocr_node,
    reasoning_node,
    action_node,
    notification_node,
)
from src.core.config import settings
from src.core.logging import get_logger

logger = get_logger(__name__)


def route_after_ingest(state: ProctorState) -> Literal["ocr_node", "end_error"]:
    """Route after ingest node based on state."""
    if state.get("current_status") == ProctorStatus.ERROR.value:
        return "end_error"
    return "ocr_node"


def route_after_ocr(state: ProctorState) -> Literal["reasoning_node", "end_error"]:
    """Route after OCR node based on state."""
    if state.get("current_status") == ProctorStatus.ERROR.value:
        return "end_error"
    if not state.get("invoice_data"):
        return "end_error"
    return "reasoning_node"


def route_after_reasoning(
    state: ProctorState,
) -> Literal["action_node", "notification_node", "end_error"]:
    """Route after reasoning node based on discrepancy analysis."""
    status = state.get("current_status")

    if status == ProctorStatus.ERROR.value:
        return "end_error"

    if status == ProctorStatus.INFO_REQUESTED.value:
        # Need more info - go to notification to send request
        return "notification_node"

    # Continue to action node (may pause for human approval)
    return "action_node"


def route_after_action(
    state: ProctorState,
) -> Literal["notification_node", "end_error"]:
    """Route after action node."""
    if state.get("current_status") == ProctorStatus.ERROR.value:
        return "end_error"

    # Always go to notification after action
    return "notification_node"


def create_proctor_graph(
    enable_human_approval: bool | None = None,
) -> StateGraph:
    """
    Create the PROCTOR agent StateGraph.

    Args:
        enable_human_approval: Override for human approval setting.
            If None, uses settings.human_approval_enabled

    Returns:
        Compiled StateGraph ready for execution
    """
    if enable_human_approval is None:
        enable_human_approval = settings.human_approval_enabled

    logger.info(
        "creating_graph",
        human_approval_enabled=enable_human_approval,
    )

    # Create the graph builder
    graph_builder = StateGraph(ProctorState)

    # Add nodes
    graph_builder.add_node("ingest_node", ingest_node)
    graph_builder.add_node("ocr_node", ocr_node)
    graph_builder.add_node("reasoning_node", reasoning_node)
    graph_builder.add_node("action_node", action_node)
    graph_builder.add_node("notification_node", notification_node)

    # Error termination node (just passes through to END)
    def end_error_node(state: ProctorState) -> ProctorState:
        logger.error(
            "graph_terminated_with_error",
            trace_id=state.get("trace_id"),
            error_context=state.get("error_context"),
        )
        return state

    graph_builder.add_node("end_error", end_error_node)

    # Set entry point
    graph_builder.set_entry_point("ingest_node")

    # Add conditional edges
    graph_builder.add_conditional_edges(
        "ingest_node",
        route_after_ingest,
        {
            "ocr_node": "ocr_node",
            "end_error": "end_error",
        },
    )

    graph_builder.add_conditional_edges(
        "ocr_node",
        route_after_ocr,
        {
            "reasoning_node": "reasoning_node",
            "end_error": "end_error",
        },
    )

    graph_builder.add_conditional_edges(
        "reasoning_node",
        route_after_reasoning,
        {
            "action_node": "action_node",
            "notification_node": "notification_node",
            "end_error": "end_error",
        },
    )

    graph_builder.add_conditional_edges(
        "action_node",
        route_after_action,
        {
            "notification_node": "notification_node",
            "end_error": "end_error",
        },
    )

    # Notification node always goes to END
    graph_builder.add_edge("notification_node", END)
    graph_builder.add_edge("end_error", END)

    # Compile with checkpointer for human-in-the-loop support
    checkpointer = MemorySaver()

    # Configure interrupt points for human approval
    interrupt_before = []
    if enable_human_approval:
        interrupt_before = ["action_node"]
        logger.info("human_in_the_loop_enabled", interrupt_before=interrupt_before)

    graph = graph_builder.compile(
        checkpointer=checkpointer,
        interrupt_before=interrupt_before if interrupt_before else None,
    )

    logger.info("graph_created_successfully")

    return graph


async def run_proctor_graph(
    initial_state: ProctorState,
    thread_id: str | None = None,
    human_decision: str | None = None,
) -> ProctorState:
    """
    Execute the PROCTOR graph with the given initial state.

    Args:
        initial_state: Starting state for the graph
        thread_id: Thread ID for checkpointing (uses trace_id if not provided)
        human_decision: Human decision to inject (for resuming after interrupt)

    Returns:
        Final ProctorState after graph execution
    """
    graph = create_proctor_graph()

    tid = thread_id or initial_state.get("trace_id", "default")
    config = {"configurable": {"thread_id": tid}}

    # If human decision provided, inject it into state
    if human_decision:
        initial_state = ProctorState(
            **initial_state,
            human_decision=human_decision,
        )

    logger.info(
        "graph_execution_started",
        trace_id=initial_state.get("trace_id"),
        thread_id=tid,
        has_human_decision=human_decision is not None,
    )

    # Run the graph
    result = await graph.ainvoke(initial_state, config)

    logger.info(
        "graph_execution_completed",
        trace_id=result.get("trace_id"),
        final_status=result.get("current_status"),
        final_action=result.get("final_action"),
    )

    return result


def get_graph_visualization() -> str:
    """
    Get ASCII visualization of the graph topology.

    Returns:
        ASCII art representation of the graph
    """
    return """
    PROCTOR Agent Graph Topology
    ============================

    ┌─────────────────┐
    │     START       │
    └────────┬────────┘
             │
             ▼
    ┌─────────────────┐
    │   IngestNode    │──────┐
    └────────┬────────┘      │
             │               │ (error)
             ▼               │
    ┌─────────────────┐      │
    │    OCRNode      │──────┤
    └────────┬────────┘      │
             │               │
             ▼               │
    ┌─────────────────┐      │
    │ ReasoningNode   │──────┤
    └────────┬────────┘      │
             │               │
    ┌────────┴────────┐      │
    │ (info_request)  │      │
    │       │         │      │
    │       ▼         │      │
    │  ┌──────────┐   │      │
    │  │ActionNode│◄──┼──────┼── [HUMAN-IN-THE-LOOP]
    │  └────┬─────┘   │      │   interrupt_before
    │       │         │      │
    └───────┼─────────┘      │
            │                │
            ▼                │
    ┌─────────────────┐      │
    │NotificationNode │      │
    └────────┬────────┘      │
             │               │
             ▼               ▼
    ┌─────────────────────────┐
    │          END            │
    └─────────────────────────┘
    """
