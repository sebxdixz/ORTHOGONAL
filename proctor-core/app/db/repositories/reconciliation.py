"""Reconciliation case repository for database operations."""

from datetime import datetime, timezone, date
from decimal import Decimal
from typing import Any, Literal
from uuid import uuid4

import structlog


logger = structlog.get_logger(__name__)


# In-memory store for development
_CASES_STORE: dict[str, dict] = {}
_HISTORY_STORE: dict[str, list[dict]] = {}


CaseStatus = Literal[
    "pending", "processing", "matched", "discrepancy_found",
    "pending_approval", "approved", "rejected", "claimed", "closed"
]

Resolution = Literal[
    "auto_approved", "human_approved", "rejected", "claim_sent", "written_off"
]


class ReconciliationRepository:
    """Repository for reconciliation case CRUD operations."""
    
    def __init__(self, db_session=None):
        """
        Initialize repository.
        
        Args:
            db_session: Database session (SQLAlchemy AsyncSession)
        """
        self.db = db_session
    
    async def create(
        self,
        tenant_id: str,
        trace_id: str,
        invoice_number: str,
        invoice_amount: Decimal,
        **kwargs,
    ) -> dict:
        """
        Create a new reconciliation case.
        
        Args:
            tenant_id: Tenant ID
            trace_id: PROCTOR trace ID
            invoice_number: Invoice number
            invoice_amount: Invoice total amount
            **kwargs: Additional fields
            
        Returns:
            Created case dict
        """
        case_id = str(uuid4())
        now = datetime.now(timezone.utc)
        
        # Calculate differences if PO amount provided
        po_amount = kwargs.get("po_amount")
        po_vs_invoice_diff = None
        if po_amount is not None:
            po_vs_invoice_diff = invoice_amount - Decimal(str(po_amount))
        
        case = {
            "id": case_id,
            "tenant_id": tenant_id,
            "vendor_id": kwargs.get("vendor_id"),
            "po_number": kwargs.get("po_number"),
            "grn_number": kwargs.get("grn_number"),
            "invoice_number": invoice_number,
            "status": kwargs.get("status", "pending"),
            "po_date": kwargs.get("po_date"),
            "grn_date": kwargs.get("grn_date"),
            "invoice_date": kwargs.get("invoice_date"),
            "due_date": kwargs.get("due_date"),
            "currency": kwargs.get("currency", "USD"),
            "po_amount": po_amount,
            "grn_amount": kwargs.get("grn_amount"),
            "invoice_amount": invoice_amount,
            "po_vs_invoice_diff": po_vs_invoice_diff,
            "grn_vs_invoice_diff": kwargs.get("grn_vs_invoice_diff"),
            "match_score": kwargs.get("match_score", Decimal("0")),
            "confidence_score": kwargs.get("confidence_score", Decimal("0")),
            "discrepancies": kwargs.get("discrepancies", []),
            "resolution": kwargs.get("resolution"),
            "resolution_notes": kwargs.get("resolution_notes"),
            "resolved_by": kwargs.get("resolved_by"),
            "resolved_at": kwargs.get("resolved_at"),
            "trace_id": trace_id,
            "agent_version": kwargs.get("agent_version", "1.0.0"),
            "processing_time_ms": kwargs.get("processing_time_ms"),
            "created_at": now.isoformat(),
            "updated_at": now.isoformat(),
            "closed_at": None,
            "is_deleted": False,
            "deleted_at": None,
        }
        
        # Calculate fiscal period
        invoice_dt = kwargs.get("invoice_date") or now.date()
        if isinstance(invoice_dt, str):
            invoice_dt = date.fromisoformat(invoice_dt)
        case["fiscal_year"] = invoice_dt.year
        case["fiscal_month"] = invoice_dt.month
        
        _CASES_STORE[case_id] = case
        _HISTORY_STORE[case_id] = []
        
        # Add creation event to history
        await self.add_history(
            case_id=case_id,
            action="created",
            actor_type="system",
            actor_id="proctor_agent",
            new_value={"status": case["status"]},
        )
        
        logger.info(
            "case_created",
            case_id=case_id,
            trace_id=trace_id,
            invoice_number=invoice_number,
        )
        
        return case
    
    async def get_by_id(self, case_id: str) -> dict | None:
        """Get case by ID."""
        return _CASES_STORE.get(case_id)
    
    async def get_by_trace_id(self, trace_id: str) -> dict | None:
        """Get case by PROCTOR trace ID."""
        for case in _CASES_STORE.values():
            if case.get("trace_id") == trace_id:
                return case
        return None
    
    async def list_by_tenant(
        self,
        tenant_id: str,
        year: int | None = None,
        month: int | None = None,
        status: str | None = None,
        vendor_id: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[dict]:
        """
        List cases for a tenant with optional filters.
        
        Args:
            tenant_id: Tenant ID
            year: Filter by fiscal year
            month: Filter by fiscal month
            status: Filter by status
            vendor_id: Filter by vendor
            limit: Max results
            offset: Pagination offset
            
        Returns:
            List of cases
        """
        cases = []
        
        for case in _CASES_STORE.values():
            if case.get("tenant_id") != tenant_id:
                continue
            if case.get("is_deleted"):
                continue
            if year and case.get("fiscal_year") != year:
                continue
            if month and case.get("fiscal_month") != month:
                continue
            if status and case.get("status") != status:
                continue
            if vendor_id and case.get("vendor_id") != vendor_id:
                continue
            
            cases.append(case)
        
        # Sort by created_at descending
        cases.sort(key=lambda c: c.get("created_at", ""), reverse=True)
        
        return cases[offset:offset + limit]
    
    async def update_status(
        self,
        case_id: str,
        status: CaseStatus,
        resolution: Resolution | None = None,
        resolved_by: str | None = None,
        notes: str | None = None,
    ) -> dict | None:
        """Update case status and resolution."""
        case = _CASES_STORE.get(case_id)
        if not case:
            return None
        
        previous_status = case.get("status")
        now = datetime.now(timezone.utc)
        
        case["status"] = status
        case["updated_at"] = now.isoformat()
        
        if resolution:
            case["resolution"] = resolution
            case["resolved_at"] = now.isoformat()
            case["resolved_by"] = resolved_by
        
        if notes:
            case["resolution_notes"] = notes
        
        if status == "closed":
            case["closed_at"] = now.isoformat()
        
        # Add to history
        await self.add_history(
            case_id=case_id,
            action="status_changed",
            actor_type="user" if resolved_by else "system",
            actor_id=resolved_by or "proctor_agent",
            previous_value={"status": previous_status},
            new_value={"status": status, "resolution": resolution},
            notes=notes,
        )
        
        logger.info(
            "case_status_updated",
            case_id=case_id,
            previous_status=previous_status,
            new_status=status,
            resolution=resolution,
        )
        
        return case
    
    async def add_history(
        self,
        case_id: str,
        action: str,
        actor_type: str,
        actor_id: str | None = None,
        previous_value: dict | None = None,
        new_value: dict | None = None,
        notes: str | None = None,
        ip_address: str | None = None,
    ) -> dict:
        """Add an event to case history."""
        event = {
            "id": str(uuid4()),
            "case_id": case_id,
            "action": action,
            "actor_type": actor_type,
            "actor_id": actor_id,
            "previous_value": previous_value,
            "new_value": new_value,
            "notes": notes,
            "ip_address": ip_address,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        
        if case_id not in _HISTORY_STORE:
            _HISTORY_STORE[case_id] = []
        
        _HISTORY_STORE[case_id].append(event)
        
        return event
    
    async def get_history(self, case_id: str) -> list[dict]:
        """Get case history."""
        return _HISTORY_STORE.get(case_id, [])
    
    async def get_monthly_summary(
        self,
        tenant_id: str,
        year: int,
        month: int,
    ) -> dict:
        """
        Get monthly summary for reporting.
        
        Returns aggregated KPIs for the period.
        """
        cases = await self.list_by_tenant(
            tenant_id=tenant_id,
            year=year,
            month=month,
            limit=10000,
        )
        
        total_cases = len(cases)
        total_matched = sum(1 for c in cases if c.get("status") in ["matched", "approved", "closed"])
        total_discrepancies = sum(1 for c in cases if len(c.get("discrepancies", [])) > 0)
        
        auto_approved = sum(1 for c in cases if c.get("resolution") == "auto_approved")
        human_approved = sum(1 for c in cases if c.get("resolution") == "human_approved")
        rejected = sum(1 for c in cases if c.get("resolution") == "rejected")
        claims_sent = sum(1 for c in cases if c.get("resolution") == "claim_sent")
        
        total_invoiced = sum(Decimal(str(c.get("invoice_amount", 0))) for c in cases)
        total_variance = sum(abs(Decimal(str(c.get("po_vs_invoice_diff", 0) or 0))) for c in cases)
        
        avg_match_score = (
            sum(float(c.get("match_score", 0)) for c in cases) / total_cases
            if total_cases > 0 else 0
        )
        
        avg_processing_time = (
            sum(c.get("processing_time_ms", 0) or 0 for c in cases) / total_cases
            if total_cases > 0 else 0
        )
        
        unique_vendors = len(set(c.get("vendor_id") for c in cases if c.get("vendor_id")))
        
        return {
            "tenant_id": tenant_id,
            "year": year,
            "month": month,
            "total_cases": total_cases,
            "total_matched": total_matched,
            "total_discrepancies": total_discrepancies,
            "auto_approved": auto_approved,
            "human_approved": human_approved,
            "rejected": rejected,
            "claims_sent": claims_sent,
            "total_invoiced": total_invoiced,
            "total_variance": total_variance,
            "match_rate": (total_matched / total_cases * 100) if total_cases > 0 else 0,
            "auto_approval_rate": (auto_approved / total_cases * 100) if total_cases > 0 else 0,
            "variance_rate": (float(total_variance) / float(total_invoiced) * 100) if total_invoiced > 0 else 0,
            "avg_match_score": avg_match_score,
            "avg_processing_time_ms": avg_processing_time,
            "unique_vendors": unique_vendors,
        }
