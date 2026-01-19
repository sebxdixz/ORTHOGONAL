"""PROCTOR Core - Main entry point for console simulation."""

import asyncio
from typing import Literal

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.prompt import Prompt, Confirm
from rich import print as rprint

from src.agent.state import create_initial_state, ProctorState, ProctorStatus
from src.agent.graph import create_proctor_graph, get_graph_visualization
from src.core.logging import setup_logging, get_logger, bind_trace_id
from src.core.config import settings
from src.models.discrepancy import DiscrepancyModel, Severity

console = Console()
logger = get_logger(__name__)


def print_header() -> None:
    """Print application header."""
    header = """
╔═══════════════════════════════════════════════════════════════════╗
║                                                                   ║
║   ██████╗ ██████╗  ██████╗  ██████╗████████╗ ██████╗ ██████╗      ║
║   ██╔══██╗██╔══██╗██╔═══██╗██╔════╝╚══██╔══╝██╔═══██╗██╔══██╗     ║
║   ██████╔╝██████╔╝██║   ██║██║        ██║   ██║   ██║██████╔╝     ║
║   ██╔═══╝ ██╔══██╗██║   ██║██║        ██║   ██║   ██║██╔══██╗     ║
║   ██║     ██║  ██║╚██████╔╝╚██████╗   ██║   ╚██████╔╝██║  ██║     ║
║   ╚═╝     ╚═╝  ╚═╝ ╚═════╝  ╚═════╝   ╚═╝    ╚═════╝ ╚═╝  ╚═╝     ║
║                                                                   ║
║              ORTHOGONAL - Non-Human Operations                    ║
║         Autonomous Logistics & Procurement Agent v0.1.0           ║
║                                                                   ║
╚═══════════════════════════════════════════════════════════════════╝
"""
    console.print(header, style="bold white")


def print_state_summary(state: ProctorState) -> None:
    """Print a summary of the current state."""
    table = Table(title="Processing State", show_header=True, header_style="bold cyan")
    table.add_column("Field", style="dim")
    table.add_column("Value")

    table.add_row("Trace ID", state.get("trace_id", "N/A"))
    table.add_row("Status", state.get("current_status", "N/A"))
    table.add_row("Human Approval Required", str(state.get("human_approval_required", False)))
    table.add_row("Confidence Score", f"{state.get('confidence_score', 0):.2%}")
    table.add_row("Discrepancies Found", str(len(state.get("discrepancies", []))))
    table.add_row("Final Action", state.get("final_action", "Pending"))
    table.add_row("Notification Sent", str(state.get("notification_sent", False)))

    console.print(table)


def print_invoice_summary(invoice_data: dict) -> None:
    """Print invoice summary."""
    if not invoice_data:
        console.print("[yellow]No invoice data available[/yellow]")
        return

    table = Table(title="Invoice Summary", show_header=True, header_style="bold green")
    table.add_column("Field", style="dim")
    table.add_column("Value")

    table.add_row("Invoice Number", invoice_data.get("invoice_number", "N/A"))
    table.add_row("Vendor", invoice_data.get("vendor_name", "N/A"))
    table.add_row("Currency", invoice_data.get("currency", "N/A"))
    table.add_row("Total", f"${invoice_data.get('total', 0)}")
    table.add_row("Line Items", str(len(invoice_data.get("line_items", []))))
    table.add_row("PO Reference", invoice_data.get("po_reference", "N/A"))

    console.print(table)


def print_discrepancies(discrepancies: list[DiscrepancyModel]) -> None:
    """Print discrepancies in a formatted table."""
    if not discrepancies:
        console.print("[green]✓ No discrepancies found![/green]")
        return

    table = Table(title="Discrepancies Detected", show_header=True, header_style="bold red")
    table.add_column("#", style="dim", width=3)
    table.add_column("Severity", width=10)
    table.add_column("Type", width=20)
    table.add_column("Field", width=15)
    table.add_column("Expected", width=15)
    table.add_column("Actual", width=15)
    table.add_column("Diff", width=10)

    severity_colors = {
        Severity.LOW: "green",
        Severity.MEDIUM: "yellow",
        Severity.HIGH: "orange1",
        Severity.CRITICAL: "red bold",
    }

    for i, disc in enumerate(discrepancies, 1):
        color = severity_colors.get(disc.severity, "white")
        table.add_row(
            str(i),
            f"[{color}]{disc.severity.value.upper()}[/{color}]",
            disc.type.value,
            disc.field,
            disc.expected_value[:15],
            disc.actual_value[:15],
            disc.formatted_difference,
        )

    console.print(table)


def print_messages(messages: list[str]) -> None:
    """Print processing messages."""
    console.print("\n[bold cyan]Processing Log:[/bold cyan]")
    for msg in messages:
        console.print(f"  {msg}")


def get_human_decision() -> Literal["approve", "reject", "claim", "info_request"]:
    """Prompt user for decision."""
    console.print("\n[bold yellow]Human Decision Required[/bold yellow]")
    console.print("Please review the discrepancies above and choose an action:\n")
    console.print("  [green]1. APPROVE[/green] - Accept the invoice despite discrepancies")
    console.print("  [red]2. REJECT[/red]  - Reject the invoice")
    console.print("  [yellow]3. CLAIM[/yellow]   - Send a claim to the vendor")
    console.print("  [blue]4. INFO[/blue]    - Request additional information\n")

    choice = Prompt.ask(
        "Enter your choice",
        choices=["1", "2", "3", "4", "approve", "reject", "claim", "info"],
        default="1",
    )

    mapping = {
        "1": "approve",
        "2": "reject",
        "3": "claim",
        "4": "info_request",
        "approve": "approve",
        "reject": "reject",
        "claim": "claim",
        "info": "info_request",
    }

    return mapping[choice]


async def run_simulation(invoice_key: str, enable_hitl: bool = True) -> ProctorState:
    """
    Run a simulation with the specified invoice.

    Args:
        invoice_key: Key of the mock invoice to process
        enable_hitl: Enable human-in-the-loop

    Returns:
        Final state after processing
    """
    console.print(f"\n[bold]Starting simulation with invoice: {invoice_key}[/bold]")
    console.print(f"Human-in-the-loop: {'Enabled' if enable_hitl else 'Disabled'}\n")

    # Create initial state
    initial_state = create_initial_state(
        raw_input={
            "type": "invoice_key",
            "invoice_key": invoice_key,
        }
    )

    bind_trace_id(initial_state["trace_id"])
    console.print(f"[dim]Trace ID: {initial_state['trace_id']}[/dim]\n")

    # Create graph
    graph = create_proctor_graph(enable_human_approval=enable_hitl)
    config = {"configurable": {"thread_id": initial_state["trace_id"]}}

    # Run graph
    console.print("[cyan]Processing...[/cyan]")
    result = await graph.ainvoke(initial_state, config)

    # Show results
    console.print("\n" + "=" * 60 + "\n")
    print_invoice_summary(result.get("invoice_data", {}))

    discrepancies = result.get("discrepancies", [])
    if discrepancies:
        console.print()
        print_discrepancies(discrepancies)

    # Check if human decision needed
    if (
        enable_hitl
        and result.get("human_approval_required")
        and not result.get("human_decision")
        and result.get("current_status") == ProctorStatus.AWAITING_APPROVAL.value
    ):
        decision = get_human_decision()
        console.print(f"\n[bold]Decision: {decision.upper()}[/bold]")

        # Resume with decision
        result = ProctorState(**result, human_decision=decision)
        result = await graph.ainvoke(result, config)

    # Final summary
    console.print("\n" + "=" * 60 + "\n")
    print_state_summary(result)

    if result.get("messages"):
        print_messages(result["messages"])

    return result


def select_invoice() -> str:
    """Let user select which invoice to process."""
    console.print("\n[bold]Available Test Invoices:[/bold]\n")
    console.print("  1. [green]invoice_normal[/green]         - No discrepancies")
    console.print("  2. [yellow]invoice_with_discrepancies[/yellow] - Quantity & price mismatches")
    console.print("  3. [red]invoice_missing_sku[/red]       - SKU not in PO\n")

    choice = Prompt.ask(
        "Select invoice",
        choices=["1", "2", "3"],
        default="1",
    )

    mapping = {
        "1": "invoice_normal",
        "2": "invoice_with_discrepancies",
        "3": "invoice_missing_sku",
    }

    return mapping[choice]


async def main_menu() -> None:
    """Main interactive menu."""
    while True:
        console.print("\n[bold cyan]Main Menu[/bold cyan]\n")
        console.print("  1. Run Simulation (with Human-in-the-Loop)")
        console.print("  2. Run Simulation (Auto mode)")
        console.print("  3. Show Graph Topology")
        console.print("  4. Show Configuration")
        console.print("  5. Exit\n")

        choice = Prompt.ask("Select option", choices=["1", "2", "3", "4", "5"], default="1")

        if choice == "1":
            invoice_key = select_invoice()
            await run_simulation(invoice_key, enable_hitl=True)

        elif choice == "2":
            invoice_key = select_invoice()
            await run_simulation(invoice_key, enable_hitl=False)

        elif choice == "3":
            console.print(get_graph_visualization())

        elif choice == "4":
            console.print(Panel(
                f"""
Environment: {settings.env}
Log Level: {settings.log_level}
Human Approval Enabled: {settings.human_approval_enabled}
Discrepancy Threshold: {settings.discrepancy_threshold:.0%}
Auto-Approve Limit: ${settings.auto_approve_limit}
Critical Threshold: ${settings.critical_threshold}
                """,
                title="Configuration",
            ))

        elif choice == "5":
            console.print("[bold]Goodbye![/bold]")
            break


def main() -> None:
    """Main entry point."""
    setup_logging()
    print_header()

    console.print(f"[dim]Environment: {settings.env} | Log Level: {settings.log_level}[/dim]")

    try:
        asyncio.run(main_menu())
    except KeyboardInterrupt:
        console.print("\n[yellow]Interrupted by user[/yellow]")
    except Exception as e:
        console.print(f"\n[red]Error: {e}[/red]")
        logger.exception("main_error")
        raise


if __name__ == "__main__":
    main()
