"""
Extraction LLM - GPT-4o-mini powered JSON structuring.

Uses ModelRouter to ensure GPT-4o-mini is used for extraction tasks.
This is a LOW complexity task - using Sonnet here wastes money!

Cost: ~$0.00015/1K input + $0.0006/1K output (10x cheaper than Sonnet)
Latency: ~500ms
"""

import json
from decimal import Decimal
from typing import Any

import structlog


logger = structlog.get_logger(__name__)


class ExtractionLLM:
    """
    LLM-powered JSON extraction and structuring.
    
    Use cases:
    - Convert raw OCR text to structured JSON
    - Normalize vendor/product names
    - Extract PO references from text
    - Map invoice fields to schema
    
    NOT for:
    - Reading documents (use VisionOCRProcessor)
    - Math calculations (use ArbiterMathEngine)
    """
    
    def __init__(self):
        """Initialize extraction LLM."""
        self.logger = structlog.get_logger(__name__)
        self._client = None
        self._total_cost = 0.0
    
    @property
    def client(self):
        """Lazy-load the extraction client (GPT-4o-mini)."""
        if self._client is None:
            from app.core.llm_factory import get_proctor_extraction_client
            self._client = get_proctor_extraction_client()
        return self._client
    
    async def extract_to_schema(
        self,
        raw_text: str,
        target_schema: dict[str, Any],
        context: str = "",
    ) -> dict[str, Any]:
        """
        Extract structured data from raw text according to schema.
        
        Args:
            raw_text: Raw OCR or unstructured text
            target_schema: JSON schema to conform to
            context: Additional context for extraction
            
        Returns:
            Structured data matching schema
        """
        schema_str = json.dumps(target_schema, indent=2)
        
        prompt = f"""Extract structured data from this text according to the schema.

TEXT:
{raw_text}

TARGET SCHEMA:
{schema_str}
{f"CONTEXT: {context}" if context else ""}

Return ONLY valid JSON matching the schema. Use null for missing fields."""

        result = await self.client.complete(
            prompt=prompt,
            system="You are a precise data extraction system. Return only valid JSON.",
            json_mode=True,
            temperature=0.0,
        )
        
        self._total_cost += result.get("cost_usd", 0)
        
        self.logger.info(
            "extraction_complete",
            model=result.get("model"),
            cost=result.get("cost_usd"),
        )
        
        return json.loads(result["content"])
    
    async def normalize_vendor_name(
        self,
        raw_name: str,
        known_vendors: list[str] | None = None,
    ) -> str:
        """
        Normalize a vendor name to canonical form.
        
        Args:
            raw_name: Raw vendor name from document
            known_vendors: Optional list of known vendor names
            
        Returns:
            Normalized vendor name
        """
        vendors_context = ""
        if known_vendors:
            vendors_context = f"\nKnown vendors: {', '.join(known_vendors[:20])}"
        
        prompt = f"""Normalize this vendor name to a clean, canonical form.

Raw name: {raw_name}
{vendors_context}

Rules:
- Remove extra whitespace and punctuation
- Expand common abbreviations (Inc -> Incorporated, Corp -> Corporation)
- Use title case
- If it matches a known vendor, use that exact name

Return ONLY the normalized name, nothing else."""

        result = await self.client.complete(
            prompt=prompt,
            temperature=0.0,
        )
        
        self._total_cost += result.get("cost_usd", 0)
        
        return result["content"].strip()
    
    async def extract_po_reference(
        self,
        text: str,
    ) -> str | None:
        """
        Extract PO reference number from free text.
        
        Args:
            text: Text containing potential PO reference
            
        Returns:
            PO reference or None if not found
        """
        prompt = f"""Extract the Purchase Order (PO) reference number from this text.

Text: {text}

Common formats:
- PO-12345, PO#12345, PO 12345
- Purchase Order 12345
- Order Number: 12345

Return ONLY the PO number (e.g., "PO-12345") or "null" if not found."""

        result = await self.client.complete(
            prompt=prompt,
            temperature=0.0,
        )
        
        self._total_cost += result.get("cost_usd", 0)
        
        content = result["content"].strip()
        
        if content.lower() in ("null", "none", "not found", "n/a"):
            return None
        
        return content
    
    async def classify_discrepancy(
        self,
        discrepancy_data: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Classify a discrepancy and suggest resolution.
        
        Args:
            discrepancy_data: Dict with expected, actual, field info
            
        Returns:
            Classification with type, severity, suggested_action
        """
        prompt = f"""Classify this invoice discrepancy and suggest a resolution.

Discrepancy:
{json.dumps(discrepancy_data, indent=2)}

Return JSON with:
{{
  "type": "quantity_mismatch|price_mismatch|missing_item|duplicate|tax_error|other",
  "severity": "low|medium|high|critical",
  "likely_cause": "brief explanation",
  "suggested_action": "auto_approve|request_review|reject|escalate",
  "confidence": 0.0-1.0
}}"""

        result = await self.client.complete(
            prompt=prompt,
            system="You are a financial audit expert. Be conservative - when in doubt, escalate.",
            json_mode=True,
            temperature=0.0,
        )
        
        self._total_cost += result.get("cost_usd", 0)
        
        return json.loads(result["content"])
    
    def get_total_cost(self) -> float:
        """Get total API cost in USD."""
        return self._total_cost
