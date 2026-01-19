"""
Vision OCR Processor - Claude Sonnet-powered document extraction.

Uses ModelRouter to ensure Claude 3.5 Sonnet is always used for vision tasks.
This is the ONLY correct model for reading complex tables and invoices.

Cost: ~$0.003/1K input + $0.015/1K output
Latency: ~2-3 seconds per document
"""

import base64
import json
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import structlog

from src.core.exceptions import OCRExtractionError
from src.models.invoice import InvoiceLineItem, InvoiceModel


logger = structlog.get_logger(__name__)


# Extraction prompts
INVOICE_EXTRACTION_PROMPT = """Extract all structured data from this invoice image/document.

Return a JSON object with EXACTLY this structure:
{
  "invoice_number": "string",
  "vendor_id": "string or null",
  "vendor_name": "string",
  "vendor_email": "string or null",
  "vendor_address": "string or null",
  "issue_date": "YYYY-MM-DD",
  "due_date": "YYYY-MM-DD or null",
  "currency": "USD/EUR/etc",
  "po_reference": "string or null",
  "line_items": [
    {
      "sku": "string or null",
      "description": "string",
      "quantity": number,
      "unit_price": number,
      "total": number
    }
  ],
  "subtotal": number,
  "tax_rate": number (as decimal, e.g., 0.08 for 8%),
  "tax": number,
  "discount": number or 0,
  "total": number,
  "notes": "string or null",
  "payment_terms": "string or null"
}

IMPORTANT:
- Extract ALL line items, even if partially visible
- Use null for missing fields, not empty strings
- Ensure all numbers are numeric, not strings
- Currency amounts should be decimals (e.g., 1234.56)
- Dates must be in YYYY-MM-DD format
- If unsure about a value, make your best inference from context"""

SYSTEM_PROMPT = """You are a highly accurate document extraction system specialized in invoices and financial documents.
- Extract data with extreme precision
- Handle poor quality scans and handwritten notes
- Recognize multiple languages and currencies
- Return ONLY valid JSON, no markdown or explanations"""


class VisionOCRProcessor:
    """
    Production OCR processor using Claude 3.5 Sonnet for vision.
    
    This processor:
    1. Loads PDF/image documents
    2. Sends to Claude Sonnet for vision extraction
    3. Parses structured JSON response
    4. Returns validated InvoiceModel
    """
    
    def __init__(self):
        """Initialize vision OCR processor."""
        self.logger = structlog.get_logger(__name__)
        self._client = None
        self._process_count = 0
        self._total_cost = 0.0
    
    @property
    def client(self):
        """Lazy-load the vision client."""
        if self._client is None:
            from app.core.llm_factory import get_proctor_vision_client
            self._client = get_proctor_vision_client()
        return self._client
    
    def _load_document(self, path: str | Path) -> tuple[bytes, str]:
        """
        Load document and determine MIME type.
        
        Returns:
            Tuple of (bytes, mime_type)
        """
        path = Path(path)
        
        if not path.exists():
            raise OCRExtractionError(
                message=f"Document not found: {path}",
                document_type="file",
                details={"path": str(path)},
            )
        
        content = path.read_bytes()
        
        # Determine MIME type
        suffix = path.suffix.lower()
        mime_map = {
            ".pdf": "application/pdf",
            ".png": "image/png",
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".gif": "image/gif",
            ".webp": "image/webp",
            ".tiff": "image/tiff",
            ".tif": "image/tiff",
        }
        
        mime_type = mime_map.get(suffix, "application/octet-stream")
        
        return content, mime_type
    
    def _pdf_to_images(self, pdf_bytes: bytes) -> list[bytes]:
        """
        Convert PDF pages to images for vision processing.
        
        Returns:
            List of PNG image bytes, one per page
        """
        try:
            import fitz  # PyMuPDF
            
            doc = fitz.open(stream=pdf_bytes, filetype="pdf")
            images = []
            
            for page_num in range(len(doc)):
                page = doc.load_page(page_num)
                # Render at 150 DPI for good quality
                pix = page.get_pixmap(matrix=fitz.Matrix(150/72, 150/72))
                images.append(pix.tobytes("png"))
            
            doc.close()
            return images
            
        except ImportError:
            self.logger.warning("pymupdf_not_available", fallback="first_page_only")
            # Return the PDF bytes directly - Claude can handle PDFs
            return [pdf_bytes]
    
    def _parse_response(self, content: str) -> dict[str, Any]:
        """Parse JSON response from Claude."""
        # Clean up response
        content = content.strip()
        
        # Remove markdown code blocks if present
        if content.startswith("```"):
            lines = content.split("\n")
            content = "\n".join(lines[1:-1] if lines[-1] == "```" else lines[1:])
        
        try:
            return json.loads(content)
        except json.JSONDecodeError as e:
            self.logger.error("json_parse_error", content=content[:500], error=str(e))
            raise OCRExtractionError(
                message="Failed to parse extraction response",
                document_type="json",
                details={"error": str(e), "response_preview": content[:200]},
            )
    
    def _to_invoice_model(self, data: dict[str, Any]) -> InvoiceModel:
        """Convert extracted data to InvoiceModel."""
        # Parse dates
        def parse_date(val: str | None) -> date | None:
            if not val:
                return None
            try:
                return datetime.strptime(val, "%Y-%m-%d").date()
            except ValueError:
                return None
        
        # Parse line items
        line_items = []
        for item in data.get("line_items", []):
            line_items.append(InvoiceLineItem(
                sku=item.get("sku"),
                description=item.get("description", "Unknown Item"),
                quantity=int(item.get("quantity", 1)),
                unit_price=Decimal(str(item.get("unit_price", 0))),
                total=Decimal(str(item.get("total", 0))),
            ))
        
        return InvoiceModel(
            invoice_number=data.get("invoice_number", "UNKNOWN"),
            vendor_id=data.get("vendor_id"),
            vendor_name=data.get("vendor_name", "Unknown Vendor"),
            vendor_email=data.get("vendor_email"),
            issue_date=parse_date(data.get("issue_date")) or date.today(),
            due_date=parse_date(data.get("due_date")),
            currency=data.get("currency", "USD"),
            line_items=line_items,
            subtotal=Decimal(str(data.get("subtotal", 0))),
            tax_rate=Decimal(str(data.get("tax_rate", 0))),
            tax=Decimal(str(data.get("tax", 0))),
            total=Decimal(str(data.get("total", 0))),
            po_reference=data.get("po_reference"),
        )
    
    async def extract_from_pdf(
        self,
        pdf_path: str | Path,
        invoice_key: str | None = None,  # Ignored, for compatibility
    ) -> InvoiceModel:
        """
        Extract invoice data from a PDF document.
        
        Uses Claude 3.5 Sonnet for vision extraction.
        
        Args:
            pdf_path: Path to PDF file
            invoice_key: Ignored (mock compatibility)
            
        Returns:
            Extracted InvoiceModel
        """
        self._process_count += 1
        
        self.logger.info(
            "vision_ocr_started",
            pdf_path=str(pdf_path),
            process_count=self._process_count,
        )
        
        try:
            # Load document
            content, mime_type = self._load_document(pdf_path)
            
            # Convert PDF to images if needed
            if mime_type == "application/pdf":
                images = self._pdf_to_images(content)
            else:
                images = [content]
            
            # Call Claude Sonnet for vision
            result = await self.client.complete(
                prompt=INVOICE_EXTRACTION_PROMPT,
                system=SYSTEM_PROMPT,
                images=images,
                json_mode=True,
                temperature=0.0,
            )
            
            # Track costs
            cost = result.get("cost_usd", 0)
            self._total_cost += cost
            
            self.logger.info(
                "vision_ocr_response",
                model=result.get("model"),
                tokens=result.get("usage"),
                cost=cost,
            )
            
            # Parse response
            data = self._parse_response(result["content"])
            
            # Convert to model
            invoice = self._to_invoice_model(data)
            
            self.logger.info(
                "vision_ocr_complete",
                invoice_number=invoice.invoice_number,
                line_count=len(invoice.line_items),
                total=str(invoice.total),
                total_cost=self._total_cost,
            )
            
            return invoice
            
        except OCRExtractionError:
            raise
        except Exception as e:
            self.logger.exception("vision_ocr_error", error=str(e))
            raise OCRExtractionError(
                message=f"Vision extraction failed: {str(e)}",
                document_type="pdf",
                details={"path": str(pdf_path), "error": str(e)},
            )
    
    async def extract_from_image(
        self,
        image_bytes: bytes,
        invoice_key: str | None = None,
    ) -> InvoiceModel:
        """
        Extract invoice data from an image.
        
        Args:
            image_bytes: Image data
            invoice_key: Ignored (mock compatibility)
            
        Returns:
            Extracted InvoiceModel
        """
        self._process_count += 1
        
        self.logger.info(
            "vision_ocr_image_started",
            image_size=len(image_bytes),
            process_count=self._process_count,
        )
        
        try:
            # Call Claude Sonnet for vision
            result = await self.client.complete(
                prompt=INVOICE_EXTRACTION_PROMPT,
                system=SYSTEM_PROMPT,
                images=[image_bytes],
                json_mode=True,
                temperature=0.0,
            )
            
            # Track costs
            cost = result.get("cost_usd", 0)
            self._total_cost += cost
            
            # Parse response
            data = self._parse_response(result["content"])
            
            # Convert to model
            invoice = self._to_invoice_model(data)
            
            self.logger.info(
                "vision_ocr_image_complete",
                invoice_number=invoice.invoice_number,
                line_count=len(invoice.line_items),
            )
            
            return invoice
            
        except OCRExtractionError:
            raise
        except Exception as e:
            self.logger.exception("vision_ocr_image_error", error=str(e))
            raise OCRExtractionError(
                message=f"Vision extraction failed: {str(e)}",
                document_type="image",
                details={"error": str(e)},
            )
    
    def get_process_count(self) -> int:
        """Get total number of documents processed."""
        return self._process_count
    
    def get_total_cost(self) -> float:
        """Get total API cost in USD."""
        return self._total_cost
