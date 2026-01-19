"""Mock Email client for notifications."""

import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timezone

from src.core.logging import get_logger
from src.models.discrepancy import DiscrepancyModel

logger = get_logger(__name__)


@dataclass
class EmailRecord:
    """Record of a sent email for audit purposes."""

    to: str
    subject: str
    body: str
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    message_id: str = field(default_factory=lambda: f"MSG-{datetime.now().strftime('%Y%m%d%H%M%S')}")


class MockEmailClient:
    """Mock email client that logs emails instead of sending them."""

    def __init__(self, latency_ms: int = 50) -> None:
        """
        Initialize mock email client.

        Args:
            latency_ms: Simulated network latency in milliseconds
        """
        self.latency_ms = latency_ms
        self.sent_emails: list[EmailRecord] = []

    async def _simulate_latency(self) -> None:
        """Simulate network latency."""
        await asyncio.sleep(self.latency_ms / 1000)

    async def send_notification(
        self,
        to: str,
        subject: str,
        body: str,
    ) -> EmailRecord:
        """
        Send a notification email.

        Args:
            to: Recipient email address
            subject: Email subject
            body: Email body

        Returns:
            EmailRecord of the sent email
        """
        await self._simulate_latency()

        record = EmailRecord(to=to, subject=subject, body=body)
        self.sent_emails.append(record)

        logger.info(
            "email_sent",
            to=to,
            subject=subject,
            message_id=record.message_id,
        )

        return record

    async def send_approval_request(
        self,
        to: str,
        invoice_number: str,
        discrepancies: list[DiscrepancyModel],
        trace_id: str,
    ) -> EmailRecord:
        """
        Send an approval request email with discrepancy details.

        Args:
            to: Recipient email address
            invoice_number: Invoice being processed
            discrepancies: List of detected discrepancies
            trace_id: Trace ID for reference

        Returns:
            EmailRecord of the sent email
        """
        subject = f"[PROCTOR] Approval Required - Invoice {invoice_number}"

        body = f"""
PROCTOR - Human Approval Required
==================================

Invoice Number: {invoice_number}
Trace ID: {trace_id}
Discrepancies Found: {len(discrepancies)}

Discrepancy Details:
--------------------
"""
        for i, disc in enumerate(discrepancies, 1):
            body += f"""
{i}. [{disc.severity.value.upper()}] {disc.type.value}
   Field: {disc.field}
   Expected: {disc.expected_value}
   Actual: {disc.actual_value}
   {f'Difference: {disc.formatted_difference}' if disc.difference else ''}
"""

        body += """
--------------------

Please review and respond with:
- APPROVE: Accept the invoice as-is
- REJECT: Reject the invoice
- CLAIM: Send claim to vendor

Reference: {trace_id}
"""

        return await self.send_notification(to, subject, body)

    async def send_claim(
        self,
        vendor_email: str,
        invoice_number: str,
        po_number: str,
        discrepancies: list[DiscrepancyModel],
        trace_id: str,
    ) -> EmailRecord:
        """
        Send a claim email to a vendor.

        Args:
            vendor_email: Vendor email address
            invoice_number: Invoice number
            po_number: Related PO number
            discrepancies: List of discrepancies to claim
            trace_id: Trace ID for reference

        Returns:
            EmailRecord of the sent email
        """
        subject = f"Discrepancy Claim - Invoice {invoice_number} / PO {po_number}"

        body = f"""
Dear Vendor,

We have detected discrepancies in Invoice {invoice_number} against Purchase Order {po_number}.

Please review the following issues:
"""
        for i, disc in enumerate(discrepancies, 1):
            body += f"""
{i}. {disc.type.value.replace('_', ' ').title()}
   - Field: {disc.field}
   - PO Value: {disc.expected_value}
   - Invoice Value: {disc.actual_value}
"""

        body += f"""
Please provide:
1. Explanation for the discrepancies
2. Corrected invoice if applicable

Reference Number: {trace_id}

Best regards,
ORTHOGONAL Procurement System
"""

        return await self.send_notification(vendor_email, subject, body)

    async def send_completion_report(
        self,
        to: str,
        invoice_number: str,
        action_taken: str,
        trace_id: str,
        details: dict | None = None,
    ) -> EmailRecord:
        """
        Send a completion report email.

        Args:
            to: Recipient email address
            invoice_number: Processed invoice number
            action_taken: Action that was taken
            trace_id: Trace ID
            details: Additional details

        Returns:
            EmailRecord of the sent email
        """
        subject = f"[PROCTOR] Processing Complete - Invoice {invoice_number}"

        body = f"""
PROCTOR - Processing Complete
==============================

Invoice Number: {invoice_number}
Trace ID: {trace_id}
Action Taken: {action_taken}
Timestamp: {datetime.now(timezone.utc).isoformat()}
"""

        if details:
            body += "\nAdditional Details:\n"
            for key, value in details.items():
                body += f"  - {key}: {value}\n"

        return await self.send_notification(to, subject, body)

    def get_sent_count(self) -> int:
        """Get total number of emails sent."""
        return len(self.sent_emails)

    def get_last_email(self) -> EmailRecord | None:
        """Get the most recently sent email."""
        return self.sent_emails[-1] if self.sent_emails else None

    def clear_history(self) -> None:
        """Clear email history."""
        self.sent_emails.clear()
