"""Mock ERP client for Purchase Order retrieval."""

import asyncio
from datetime import date, timedelta
from decimal import Decimal

from src.core.exceptions import ERPConnectionError
from src.core.logging import get_logger
from src.models.purchase_order import POStatus, PurchaseOrderLineItem, PurchaseOrderModel

logger = get_logger(__name__)


# Mock database of Purchase Orders
MOCK_PURCHASE_ORDERS: dict[str, dict] = {
    "PO-2024001": {
        "po_number": "PO-2024001",
        "vendor_id": "VENDOR-001",
        "vendor_name": "Acme Supplies Inc.",
        "created_date": date.today() - timedelta(days=30),
        "expected_delivery": date.today() + timedelta(days=5),
        "currency": "USD",
        "status": POStatus.OPEN,
        "line_items": [
            {
                "sku": "SKU-A001",
                "description": "Industrial Widget Type A",
                "quantity_ordered": 100,
                "quantity_received": 0,
                "unit_price": Decimal("25.00"),
            },
            {
                "sku": "SKU-B002",
                "description": "Industrial Widget Type B",
                "quantity_ordered": 50,
                "quantity_received": 0,
                "unit_price": Decimal("45.00"),
            },
            {
                "sku": "SKU-C003",
                "description": "Premium Connector Set",
                "quantity_ordered": 200,
                "quantity_received": 0,
                "unit_price": Decimal("12.50"),
            },
        ],
        "total_amount": Decimal("7250.00"),
        "notes": "Urgent order for Q1 production",
    },
    "PO-2024002": {
        "po_number": "PO-2024002",
        "vendor_id": "VENDOR-002",
        "vendor_name": "Global Parts Co.",
        "created_date": date.today() - timedelta(days=15),
        "expected_delivery": date.today() + timedelta(days=10),
        "currency": "USD",
        "status": POStatus.PARTIAL,
        "line_items": [
            {
                "sku": "SKU-X100",
                "description": "Electronic Component X",
                "quantity_ordered": 500,
                "quantity_received": 250,
                "unit_price": Decimal("8.00"),
            },
            {
                "sku": "SKU-Y200",
                "description": "Electronic Component Y",
                "quantity_ordered": 300,
                "quantity_received": 300,
                "unit_price": Decimal("15.00"),
            },
        ],
        "total_amount": Decimal("8500.00"),
        "notes": None,
    },
}


class MockERPClient:
    """Mock ERP client that simulates external ERP system calls."""

    def __init__(self, latency_ms: int = 100, failure_rate: float = 0.0) -> None:
        """
        Initialize mock ERP client.

        Args:
            latency_ms: Simulated network latency in milliseconds
            failure_rate: Probability of simulated failure (0.0 to 1.0)
        """
        self.latency_ms = latency_ms
        self.failure_rate = failure_rate
        self._call_count = 0

    async def _simulate_latency(self) -> None:
        """Simulate network latency."""
        await asyncio.sleep(self.latency_ms / 1000)

    def _should_fail(self) -> bool:
        """Determine if this call should simulate a failure."""
        import random
        return random.random() < self.failure_rate

    async def get_purchase_order(self, po_number: str) -> PurchaseOrderModel | None:
        """
        Retrieve a Purchase Order by its number.

        Args:
            po_number: The PO number to look up

        Returns:
            PurchaseOrderModel if found, None otherwise

        Raises:
            ERPConnectionError: If connection to ERP fails
        """
        self._call_count += 1
        logger.info("erp_get_po_request", po_number=po_number, call_count=self._call_count)

        await self._simulate_latency()

        if self._should_fail():
            logger.error("erp_connection_failed", po_number=po_number)
            raise ERPConnectionError(
                message="Failed to connect to ERP system",
                endpoint="/api/purchase-orders",
                details={"po_number": po_number},
            )

        po_data = MOCK_PURCHASE_ORDERS.get(po_number)
        if po_data is None:
            logger.warning("erp_po_not_found", po_number=po_number)
            return None

        # Convert to Pydantic model
        line_items = [PurchaseOrderLineItem(**item) for item in po_data["line_items"]]
        po_model = PurchaseOrderModel(
            po_number=po_data["po_number"],
            vendor_id=po_data["vendor_id"],
            vendor_name=po_data["vendor_name"],
            created_date=po_data["created_date"],
            expected_delivery=po_data["expected_delivery"],
            currency=po_data["currency"],
            status=po_data["status"],
            line_items=line_items,
            total_amount=po_data["total_amount"],
            notes=po_data["notes"],
        )

        logger.info(
            "erp_po_retrieved",
            po_number=po_number,
            vendor_id=po_model.vendor_id,
            line_count=len(po_model.line_items),
        )
        return po_model

    async def get_vendor_info(self, vendor_id: str) -> dict | None:
        """
        Retrieve vendor information.

        Args:
            vendor_id: The vendor ID to look up

        Returns:
            Dictionary with vendor info if found
        """
        await self._simulate_latency()

        # Mock vendor database
        vendors = {
            "VENDOR-001": {
                "vendor_id": "VENDOR-001",
                "name": "Acme Supplies Inc.",
                "email": "billing@acme-supplies.com",
                "payment_terms": "NET30",
                "rating": 4.5,
            },
            "VENDOR-002": {
                "vendor_id": "VENDOR-002",
                "name": "Global Parts Co.",
                "email": "accounts@globalparts.com",
                "payment_terms": "NET45",
                "rating": 4.2,
            },
        }

        return vendors.get(vendor_id)

    async def update_po_status(
        self, po_number: str, new_status: POStatus
    ) -> bool:
        """
        Update the status of a Purchase Order.

        Args:
            po_number: The PO number to update
            new_status: The new status to set

        Returns:
            True if update successful
        """
        await self._simulate_latency()

        if po_number in MOCK_PURCHASE_ORDERS:
            MOCK_PURCHASE_ORDERS[po_number]["status"] = new_status
            logger.info(
                "erp_po_status_updated",
                po_number=po_number,
                new_status=new_status.value,
            )
            return True

        return False
