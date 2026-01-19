"""Vendor repository for database operations."""

from datetime import datetime, timezone
from decimal import Decimal
from typing import Any
from uuid import UUID

import structlog


logger = structlog.get_logger(__name__)


# In-memory store for development (replace with actual DB queries)
_VENDORS_STORE: dict[str, dict] = {}


class VendorRepository:
    """Repository for vendor CRUD operations."""
    
    def __init__(self, db_session=None):
        """
        Initialize repository.
        
        Args:
            db_session: Database session (SQLAlchemy AsyncSession)
        """
        self.db = db_session
    
    async def get_by_id(self, vendor_id: str) -> dict | None:
        """Get vendor by ID."""
        # In-memory fallback
        if vendor_id in _VENDORS_STORE:
            return _VENDORS_STORE[vendor_id]
        
        # TODO: Implement actual DB query
        # query = select(Vendor).where(Vendor.id == vendor_id)
        # result = await self.db.execute(query)
        # return result.scalar_one_or_none()
        
        return None
    
    async def get_by_code(
        self,
        tenant_id: str,
        vendor_code: str,
    ) -> dict | None:
        """Get vendor by code within a tenant."""
        for vendor in _VENDORS_STORE.values():
            if (vendor.get("tenant_id") == tenant_id and 
                vendor.get("vendor_code") == vendor_code):
                return vendor
        return None
    
    async def get_or_create(
        self,
        tenant_id: str,
        vendor_code: str,
        name: str,
        **kwargs,
    ) -> tuple[dict, bool]:
        """
        Get existing vendor or create new one.
        
        Returns:
            Tuple of (vendor, created) where created is True if new
        """
        existing = await self.get_by_code(tenant_id, vendor_code)
        if existing:
            return existing, False
        
        # Create new vendor
        import uuid
        vendor_id = str(uuid.uuid4())
        
        vendor = {
            "id": vendor_id,
            "tenant_id": tenant_id,
            "vendor_code": vendor_code,
            "name": name,
            "email": kwargs.get("email"),
            "tax_id": kwargs.get("tax_id"),
            "payment_terms": kwargs.get("payment_terms", "NET30"),
            "currency": kwargs.get("currency", "USD"),
            "total_cases": 0,
            "total_discrepancies": 0,
            "total_amount_processed": Decimal("0"),
            "average_discrepancy_rate": Decimal("0"),
            "quality_score": Decimal("5.00"),
            "is_active": True,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
        
        _VENDORS_STORE[vendor_id] = vendor
        
        logger.info(
            "vendor_created",
            vendor_id=vendor_id,
            vendor_code=vendor_code,
            tenant_id=tenant_id,
        )
        
        return vendor, True
    
    async def list_by_tenant(
        self,
        tenant_id: str,
        active_only: bool = True,
    ) -> list[dict]:
        """List all vendors for a tenant."""
        vendors = []
        for vendor in _VENDORS_STORE.values():
            if vendor.get("tenant_id") == tenant_id:
                if active_only and not vendor.get("is_active", True):
                    continue
                vendors.append(vendor)
        
        return sorted(vendors, key=lambda v: v.get("name", ""))
    
    async def update_metrics(
        self,
        vendor_id: str,
        total_cases: int,
        total_discrepancies: int,
        total_amount: Decimal,
        discrepancy_rate: Decimal,
    ) -> dict | None:
        """
        Update vendor metrics.
        
        Called after processing cases to update aggregated stats.
        """
        if vendor_id not in _VENDORS_STORE:
            return None
        
        vendor = _VENDORS_STORE[vendor_id]
        vendor["total_cases"] = total_cases
        vendor["total_discrepancies"] = total_discrepancies
        vendor["total_amount_processed"] = total_amount
        vendor["average_discrepancy_rate"] = discrepancy_rate
        
        # Calculate quality score (5.0 = perfect, 0.0 = worst)
        # Score = 5 * (1 - discrepancy_rate)
        quality = float(5 * (1 - float(discrepancy_rate)))
        vendor["quality_score"] = Decimal(str(max(0, min(5, quality))))
        
        vendor["updated_at"] = datetime.now(timezone.utc).isoformat()
        
        logger.info(
            "vendor_metrics_updated",
            vendor_id=vendor_id,
            total_cases=total_cases,
            quality_score=vendor["quality_score"],
        )
        
        return vendor
    
    async def increment_case_count(
        self,
        vendor_id: str,
        amount: Decimal,
        has_discrepancy: bool = False,
    ) -> None:
        """Increment case count for a vendor."""
        if vendor_id not in _VENDORS_STORE:
            return
        
        vendor = _VENDORS_STORE[vendor_id]
        vendor["total_cases"] = vendor.get("total_cases", 0) + 1
        vendor["total_amount_processed"] = (
            Decimal(str(vendor.get("total_amount_processed", 0))) + amount
        )
        
        if has_discrepancy:
            vendor["total_discrepancies"] = vendor.get("total_discrepancies", 0) + 1
        
        # Recalculate rate
        total = vendor["total_cases"]
        discrepancies = vendor["total_discrepancies"]
        vendor["average_discrepancy_rate"] = Decimal(str(discrepancies / total)) if total > 0 else Decimal("0")
        
        vendor["updated_at"] = datetime.now(timezone.utc).isoformat()
