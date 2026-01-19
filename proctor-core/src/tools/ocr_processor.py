"""Mock OCR processor for document extraction."""

import asyncio
from datetime import date, timedelta
from decimal import Decimal

from src.core.exceptions import OCRExtractionError
from src.core.logging import get_logger
from src.models.invoice import InvoiceLineItem, InvoiceModel

logger = get_logger(__name__)


# Sample invoice data for simulation
SAMPLE_INVOICES: dict[str, dict] = {
    "invoice_normal": {
        "invoice_number": "INV-2024001",
        "vendor_id": "VENDOR-001",
        "vendor_name": "Acme Supplies Inc.",
        "vendor_email": "billing@acme-supplies.com",
        "issue_date": date.today() - timedelta(days=2),
        "due_date": date.today() + timedelta(days=28),
        "currency": "USD",
        "line_items": [
            {
                "sku": "SKU-A001",
                "description": "Industrial Widget Type A",
                "quantity": 100,
                "unit_price": Decimal("25.00"),
                "total": Decimal("2500.00"),
            },
            {
                "sku": "SKU-B002",
                "description": "Industrial Widget Type B",
                "quantity": 50,
                "unit_price": Decimal("45.00"),
                "total": Decimal("2250.00"),
            },
            {
                "sku": "SKU-C003",
                "description": "Premium Connector Set",
                "quantity": 200,
                "unit_price": Decimal("12.50"),
                "total": Decimal("2500.00"),
            },
        ],
        "subtotal": Decimal("7250.00"),
        "tax_rate": Decimal("0.00"),
        "tax": Decimal("0.00"),
        "total": Decimal("7250.00"),
        "po_reference": "PO-2024001",
    },
    "invoice_with_discrepancies": {
        "invoice_number": "INV-2024002",
        "vendor_id": "VENDOR-001",
        "vendor_name": "Acme Supplies Inc.",
        "vendor_email": "billing@acme-supplies.com",
        "issue_date": date.today() - timedelta(days=1),
        "due_date": date.today() + timedelta(days=29),
        "currency": "USD",
        "line_items": [
            {
                "sku": "SKU-A001",
                "description": "Industrial Widget Type A",
                "quantity": 110,  # DISCREPANCY: ordered 100
                "unit_price": Decimal("25.00"),
                "total": Decimal("2750.00"),
            },
            {
                "sku": "SKU-B002",
                "description": "Industrial Widget Type B",
                "quantity": 50,
                "unit_price": Decimal("48.00"),  # DISCREPANCY: PO says 45.00
                "total": Decimal("2400.00"),
            },
            {
                "sku": "SKU-C003",
                "description": "Premium Connector Set",
                "quantity": 200,
                "unit_price": Decimal("12.50"),
                "total": Decimal("2500.00"),
            },
        ],
        "subtotal": Decimal("7650.00"),
        "tax_rate": Decimal("0.00"),
        "tax": Decimal("0.00"),
        "total": Decimal("7650.00"),
        "po_reference": "PO-2024001",
    },
    "invoice_missing_sku": {
        "invoice_number": "INV-2024003",
        "vendor_id": "VENDOR-001",
        "vendor_name": "Acme Supplies Inc.",
        "vendor_email": "billing@acme-supplies.com",
        "issue_date": date.today(),
        "due_date": date.today() + timedelta(days=30),
        "currency": "USD",
        "line_items": [
            {
                "sku": "SKU-A001",
                "description": "Industrial Widget Type A",
                "quantity": 100,
                "unit_price": Decimal("25.00"),
                "total": Decimal("2500.00"),
            },
            {
                "sku": "SKU-UNKNOWN",  # DISCREPANCY: SKU not in PO
                "description": "Mystery Item",
                "quantity": 10,
                "unit_price": Decimal("100.00"),
                "total": Decimal("1000.00"),
            },
        ],
        "subtotal": Decimal("3500.00"),
        "tax_rate": Decimal("0.00"),
        "tax": Decimal("0.00"),
        "total": Decimal("3500.00"),
        "po_reference": "PO-2024001",
    },
}


class MockOCRProcessor:
    """Mock OCR processor that simulates document extraction."""

    def __init__(
        self,
        latency_ms: int = 200,
        failure_rate: float = 0.0,
        default_invoice: str = "invoice_normal",
    ) -> None:
        """
        Initialize mock OCR processor.

        Args:
            latency_ms: Simulated processing latency in milliseconds
            failure_rate: Probability of simulated failure (0.0 to 1.0)
            default_invoice: Key of default invoice to return
        """
        self.latency_ms = latency_ms
        self.failure_rate = failure_rate
        self.default_invoice = default_invoice
        self._process_count = 0

    async def _simulate_processing(self) -> None:
        """Simulate OCR processing time."""
        await asyncio.sleep(self.latency_ms / 1000)

    def _should_fail(self) -> bool:
        """Determine if this call should simulate a failure."""
        import random
        return random.random() < self.failure_rate

    async def extract_from_pdf(
        self,
        pdf_path: str | None = None,
        invoice_key: str | None = None,
    ) -> InvoiceModel:
        """
        Extract invoice data from a PDF document.

        Args:
            pdf_path: Path to PDF file (ignored in mock)
            invoice_key: Key to select specific mock invoice

        Returns:
            Extracted InvoiceModel

        Raises:
            OCRExtractionError: If extraction fails
        """
        self._process_count += 1
        logger.info(
            "ocr_extraction_started",
            pdf_path=pdf_path,
            invoice_key=invoice_key,
            process_count=self._process_count,
        )

        await self._simulate_processing()

        if self._should_fail():
            logger.error("ocr_extraction_failed", pdf_path=pdf_path)
            raise OCRExtractionError(
                message="Failed to extract text from document",
                document_type="pdf",
                details={"pdf_path": pdf_path},
            )

        # Select invoice data
        key = invoice_key or self.default_invoice
        invoice_data = SAMPLE_INVOICES.get(key)

        if invoice_data is None:
            invoice_data = SAMPLE_INVOICES[self.default_invoice]

        # Convert to Pydantic model
        line_items = [InvoiceLineItem(**item) for item in invoice_data["line_items"]]
        invoice = InvoiceModel(
            invoice_number=invoice_data["invoice_number"],
            vendor_id=invoice_data["vendor_id"],
            vendor_name=invoice_data["vendor_name"],
            vendor_email=invoice_data.get("vendor_email"),
            issue_date=invoice_data["issue_date"],
            due_date=invoice_data["due_date"],
            currency=invoice_data["currency"],
            line_items=line_items,
            subtotal=invoice_data["subtotal"],
            tax_rate=invoice_data.get("tax_rate", Decimal("0.00")),
            tax=invoice_data["tax"],
            total=invoice_data["total"],
            po_reference=invoice_data.get("po_reference"),
        )

        logger.info(
            "ocr_extraction_complete",
            invoice_number=invoice.invoice_number,
            line_count=len(invoice.line_items),
            total=str(invoice.total),
        )

        return invoice

    async def extract_from_image(
        self,
        image_bytes: bytes | None = None,
        invoice_key: str | None = None,
    ) -> InvoiceModel:
        """
        Extract invoice data from an image.

        Args:
            image_bytes: Image data (ignored in mock)
            invoice_key: Key to select specific mock invoice

        Returns:
            Extracted InvoiceModel
        """
        # Same implementation as PDF for mock
        return await self.extract_from_pdf(pdf_path="[image]", invoice_key=invoice_key)

    def get_available_samples(self) -> list[str]:
        """Get list of available sample invoice keys."""
        return list(SAMPLE_INVOICES.keys())

    def get_process_count(self) -> int:
        """Get total number of documents processed."""
        return self._process_count
