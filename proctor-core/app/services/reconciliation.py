"""Reconciliation service for managing 3-Way Match cases."""

from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

import structlog

from app.db.repositories.reconciliation import ReconciliationRepository
from app.db.repositories.vendors import VendorRepository
from app.services.storage.factory import StorageFactory


logger = structlog.get_logger(__name__)


class ReconciliationService:
    """
    Service for managing reconciliation cases.
    
    Orchestrates:
    - Case creation from PROCTOR results
    - Document attachment
    - Status updates
    - Vendor metrics
    """
    
    def __init__(
        self,
        case_repo: ReconciliationRepository | None = None,
        vendor_repo: VendorRepository | None = None,
    ):
        """
        Initialize service.
        
        Args:
            case_repo: Case repository (created if not provided)
            vendor_repo: Vendor repository (created if not provided)
        """
        self.case_repo = case_repo or ReconciliationRepository()
        self.vendor_repo = vendor_repo or VendorRepository()
        self.storage = StorageFactory.get_default()
    
    async def create_case_from_proctor_result(
        self,
        tenant_id: str,
        tenant_slug: str,
        trace_id: str,
        state: dict,
    ) -> dict:
        """
        Create a reconciliation case from PROCTOR agent result.
        
        Args:
            tenant_id: Tenant ID
            tenant_slug: Tenant slug for storage paths
            trace_id: PROCTOR trace ID
            state: Final state from PROCTOR agent
            
        Returns:
            Created case dict
        """
        logger.info(
            "creating_case_from_proctor",
            trace_id=trace_id,
            tenant_id=tenant_id,
        )
        
        invoice_data = state.get("invoice_data", {})
        po_data = state.get("purchase_order_data", {})
        discrepancies = state.get("discrepancies", [])
        
        # Resolve or create vendor
        vendor_id = None
        vendor_name = invoice_data.get("vendor_name") or po_data.get("vendor_name")
        vendor_code = po_data.get("vendor_id") or invoice_data.get("vendor_id")
        
        if vendor_code and vendor_name:
            vendor, _ = await self.vendor_repo.get_or_create(
                tenant_id=tenant_id,
                vendor_code=vendor_code,
                name=vendor_name,
            )
            vendor_id = vendor["id"]
        
        # Determine status based on PROCTOR result
        final_action = state.get("final_action")
        status = "pending"
        resolution = None
        
        if final_action == "auto_approved":
            status = "approved"
            resolution = "auto_approved"
        elif final_action == "human_approved":
            status = "approved"
            resolution = "human_approved"
        elif final_action == "rejected":
            status = "rejected"
            resolution = "rejected"
        elif final_action == "claim_sent":
            status = "claimed"
            resolution = "claim_sent"
        elif state.get("human_approval_required"):
            status = "pending_approval"
        elif discrepancies:
            status = "discrepancy_found"
        else:
            status = "matched"
            resolution = "auto_approved"
        
        # Extract amounts
        invoice_amount = Decimal(str(invoice_data.get("total", 0)))
        po_amount = Decimal(str(po_data.get("total_amount", 0))) if po_data else None
        
        # Serialize discrepancies
        serialized_discrepancies = []
        for disc in discrepancies:
            if hasattr(disc, "model_dump"):
                serialized_discrepancies.append(disc.model_dump(mode="json"))
            elif isinstance(disc, dict):
                serialized_discrepancies.append(disc)
        
        # Create case
        case = await self.case_repo.create(
            tenant_id=tenant_id,
            trace_id=trace_id,
            invoice_number=invoice_data.get("invoice_number", "UNKNOWN"),
            invoice_amount=invoice_amount,
            vendor_id=vendor_id,
            po_number=po_data.get("po_number") if po_data else None,
            po_amount=po_amount,
            invoice_date=invoice_data.get("invoice_date"),
            po_date=po_data.get("created_date") if po_data else None,
            currency=invoice_data.get("currency", "USD"),
            status=status,
            resolution=resolution,
            match_score=Decimal(str(state.get("confidence_score", 0))),
            confidence_score=Decimal(str(state.get("confidence_score", 0))),
            discrepancies=serialized_discrepancies,
            processing_time_ms=state.get("processing_time_ms"),
            resolved_at=datetime.now(timezone.utc).isoformat() if resolution else None,
        )
        
        # Update vendor metrics
        if vendor_id:
            await self.vendor_repo.increment_case_count(
                vendor_id=vendor_id,
                amount=invoice_amount,
                has_discrepancy=len(discrepancies) > 0,
            )
        
        logger.info(
            "case_created",
            case_id=case["id"],
            status=status,
            resolution=resolution,
            discrepancy_count=len(discrepancies),
        )
        
        return case
    
    async def attach_document(
        self,
        case_id: str,
        tenant_slug: str,
        document_type: str,
        content: bytes,
        filename: str,
        mime_type: str = "application/pdf",
    ) -> dict:
        """
        Attach a document to a case.
        
        Args:
            case_id: Case ID
            tenant_slug: Tenant slug for storage path
            document_type: Type (invoice, purchase_order, goods_receipt)
            content: File content
            filename: Original filename
            mime_type: MIME type
            
        Returns:
            Stored document record
        """
        case = await self.case_repo.get_by_id(case_id)
        if not case:
            raise ValueError(f"Case {case_id} not found")
        
        # Build storage path
        year = case.get("fiscal_year", datetime.now().year)
        month = case.get("fiscal_month", datetime.now().month)
        
        # Add hash prefix to filename for uniqueness
        import hashlib
        file_hash = hashlib.sha256(content).hexdigest()[:8]
        safe_filename = f"{filename.rsplit('.', 1)[0]}_{file_hash}.{filename.rsplit('.', 1)[-1]}"
        
        storage_path = self.storage.build_path(
            tenant_slug=tenant_slug,
            document_type=f"{document_type}s",
            year=year,
            month=month,
            filename=safe_filename,
        )
        
        # Upload to storage
        result = await self.storage.upload(
            content=content,
            path=storage_path,
            mime_type=mime_type,
        )
        
        # Create document record (in production, save to stored_documents table)
        document = {
            "id": str(__import__("uuid").uuid4()),
            "tenant_id": case["tenant_id"],
            "case_id": case_id,
            "document_type": document_type,
            "storage_provider": "local",
            "storage_bucket": self.storage.bucket,
            "storage_path": result.storage_path,
            "storage_url": result.storage_url,
            "original_filename": filename,
            "mime_type": mime_type,
            "file_size_bytes": result.file_size,
            "file_hash_sha256": result.file_hash,
            "uploaded_at": result.uploaded_at.isoformat(),
        }
        
        # Add to case history
        await self.case_repo.add_history(
            case_id=case_id,
            action="document_uploaded",
            actor_type="system",
            actor_id="proctor_agent",
            new_value={
                "document_type": document_type,
                "filename": filename,
                "hash": result.file_hash[:16],
            },
        )
        
        logger.info(
            "document_attached",
            case_id=case_id,
            document_type=document_type,
            storage_path=storage_path,
        )
        
        return document
    
    async def resolve_case(
        self,
        case_id: str,
        resolution: str,
        resolved_by: str,
        notes: str | None = None,
    ) -> dict | None:
        """
        Resolve a pending case.
        
        Args:
            case_id: Case ID
            resolution: Resolution type
            resolved_by: Who resolved it
            notes: Optional notes
            
        Returns:
            Updated case
        """
        status_map = {
            "approve": ("approved", "human_approved"),
            "reject": ("rejected", "rejected"),
            "claim": ("claimed", "claim_sent"),
        }
        
        if resolution not in status_map:
            raise ValueError(f"Invalid resolution: {resolution}")
        
        status, resolution_type = status_map[resolution]
        
        case = await self.case_repo.update_status(
            case_id=case_id,
            status=status,
            resolution=resolution_type,
            resolved_by=resolved_by,
            notes=notes,
        )
        
        return case
    
    async def get_case_with_documents(
        self,
        case_id: str,
    ) -> dict | None:
        """
        Get case with all attached documents.
        
        Returns case dict with 'documents' list included.
        """
        case = await self.case_repo.get_by_id(case_id)
        if not case:
            return None
        
        # In production, query stored_documents table
        # For now, return case without documents
        case["documents"] = []
        case["history"] = await self.case_repo.get_history(case_id)
        
        return case
