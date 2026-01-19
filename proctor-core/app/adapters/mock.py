"""Mock ERP Connector for testing and demos."""

import asyncio
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

import structlog

from app.adapters.base import BaseERPConnector
from app.models.tenant import ERPConfig


logger = structlog.get_logger(__name__)


# Mock database
MOCK_PURCHASE_ORDERS: dict[str, dict] = {
    "PO-2024001": {
        "po_number": "PO-2024001",
        "vendor_id": "VENDOR-001",
        "vendor_name": "Acme Supplies Inc.",
        "created_date": str(date.today() - timedelta(days=30)),
        "expected_delivery": str(date.today() + timedelta(days=5)),
        "currency": "USD",
        "status": "open",
        "line_items": [
            {
                "sku": "SKU-A001",
                "description": "Industrial Widget Type A",
                "quantity_ordered": 100,
                "quantity_received": 0,
                "unit_price": "25.00",
            },
            {
                "sku": "SKU-B002",
                "description": "Industrial Widget Type B",
                "quantity_ordered": 50,
                "quantity_received": 0,
                "unit_price": "45.00",
            },
            {
                "sku": "SKU-C003",
                "description": "Premium Connector Set",
                "quantity_ordered": 200,
                "quantity_received": 0,
                "unit_price": "12.50",
            },
        ],
        "total_amount": "7250.00",
        "notes": "Urgent order for Q1 production",
    },
    "PO-2024002": {
        "po_number": "PO-2024002",
        "vendor_id": "VENDOR-002",
        "vendor_name": "Global Parts Co.",
        "created_date": str(date.today() - timedelta(days=15)),
        "expected_delivery": str(date.today() + timedelta(days=10)),
        "currency": "USD",
        "status": "partial",
        "line_items": [
            {
                "sku": "SKU-X100",
                "description": "Electronic Component X",
                "quantity_ordered": 500,
                "quantity_received": 250,
                "unit_price": "8.00",
            },
        ],
        "total_amount": "4000.00",
        "notes": None,
    },
}

MOCK_VENDORS: dict[str, dict] = {
    "VENDOR-001": {
        "vendor_id": "VENDOR-001",
        "name": "Acme Supplies Inc.",
        "email": "billing@acme-supplies.com",
        "payment_terms": "NET30",
        "rating": 4.5,
        "active": True,
    },
    "VENDOR-002": {
        "vendor_id": "VENDOR-002",
        "name": "Global Parts Co.",
        "email": "accounts@globalparts.com",
        "payment_terms": "NET45",
        "rating": 4.2,
        "active": True,
    },
}

MOCK_INVOICES: dict[str, dict] = {}


class MockERPConnector(BaseERPConnector):
    """
    Mock ERP connector for testing and demos.
    
    Returns hardcoded data and simulates network latency.
    """
    
    def __init__(
        self,
        config: ERPConfig | None = None,
        latency_ms: int = 50,
        failure_rate: float = 0.0,
    ) -> None:
        """
        Initialize mock connector.
        
        Args:
            config: ERP configuration (optional for mock)
            latency_ms: Simulated latency in milliseconds
            failure_rate: Probability of simulated failure (0.0-1.0)
        """
        if config is None:
            from app.models.tenant import ERPType
            config = ERPConfig(
                erp_type=ERPType.MOCK,
                base_url="https://mock.erp.local",
            )
        
        super().__init__(config)
        self.latency_ms = latency_ms
        self.failure_rate = failure_rate
    
    async def _simulate_latency(self) -> None:
        """Simulate network latency."""
        if self.latency_ms > 0:
            await asyncio.sleep(self.latency_ms / 1000)
    
    async def connect(self) -> None:
        """Simulate connection."""
        await self._simulate_latency()
        self._connected = True
        logger.debug("mock_erp_connected")
    
    async def disconnect(self) -> None:
        """Simulate disconnection."""
        self._connected = False
        logger.debug("mock_erp_disconnected")
    
    async def health_check(self) -> bool:
        """Always healthy for mock."""
        await self._simulate_latency()
        return True
    
    async def get_purchase_order(self, po_number: str) -> dict | None:
        """Get mock PO."""
        await self._simulate_latency()
        
        po = MOCK_PURCHASE_ORDERS.get(po_number)
        if po:
            logger.debug("mock_po_found", po_number=po_number)
        else:
            logger.debug("mock_po_not_found", po_number=po_number)
        
        return po
    
    async def search_purchase_orders(
        self,
        vendor_id: str | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
        status: str | None = None,
        limit: int = 100,
    ) -> list[dict]:
        """Search mock POs."""
        await self._simulate_latency()
        
        results = []
        for po in MOCK_PURCHASE_ORDERS.values():
            if vendor_id and po.get("vendor_id") != vendor_id:
                continue
            if status and po.get("status") != status:
                continue
            results.append(po)
            if len(results) >= limit:
                break
        
        return results
    
    async def update_purchase_order_status(
        self,
        po_number: str,
        new_status: str,
        notes: str | None = None,
    ) -> bool:
        """Update mock PO status."""
        await self._simulate_latency()
        
        if po_number in MOCK_PURCHASE_ORDERS:
            MOCK_PURCHASE_ORDERS[po_number]["status"] = new_status
            if notes:
                MOCK_PURCHASE_ORDERS[po_number]["notes"] = notes
            logger.info("mock_po_updated", po_number=po_number, new_status=new_status)
            return True
        
        return False
    
    async def get_invoice(self, invoice_number: str) -> dict | None:
        """Get mock invoice."""
        await self._simulate_latency()
        return MOCK_INVOICES.get(invoice_number)
    
    async def create_invoice(
        self,
        invoice_data: dict,
        po_reference: str | None = None,
    ) -> str:
        """Create mock invoice."""
        await self._simulate_latency()
        
        invoice_number = invoice_data.get("invoice_number", f"INV-MOCK-{len(MOCK_INVOICES) + 1}")
        MOCK_INVOICES[invoice_number] = {
            **invoice_data,
            "po_reference": po_reference,
            "created_in_erp": True,
        }
        
        logger.info("mock_invoice_created", invoice_number=invoice_number)
        return invoice_number
    
    async def check_duplicate_invoice(
        self,
        invoice_number: str,
        vendor_id: str,
    ) -> bool:
        """Check for duplicate mock invoice."""
        await self._simulate_latency()
        
        for inv in MOCK_INVOICES.values():
            if (inv.get("invoice_number") == invoice_number and 
                inv.get("vendor_id") == vendor_id):
                return True
        
        return False
    
    async def get_vendor(self, vendor_id: str) -> dict | None:
        """Get mock vendor."""
        await self._simulate_latency()
        return MOCK_VENDORS.get(vendor_id)
