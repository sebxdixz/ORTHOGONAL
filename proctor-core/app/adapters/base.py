"""Abstract Base Class for ERP Connectors."""

from abc import ABC, abstractmethod
from typing import Any

from app.models.tenant import ERPConfig


class BaseERPConnector(ABC):
    """
    Abstract Base Class for ERP connectors.
    
    All ERP adapters (SAP, Softland, Odoo, etc.) MUST implement these methods.
    This is the PORT in hexagonal architecture.
    """
    
    def __init__(self, config: ERPConfig) -> None:
        """
        Initialize connector with configuration.
        
        Args:
            config: ERPConfig with URL, credentials, timeouts, etc.
        """
        self.config = config
        self._connected = False
    
    @abstractmethod
    async def connect(self) -> None:
        """
        Establish connection with the ERP.
        
        May include authentication, token retrieval, etc.
        
        Raises:
            ERPConnectionError: If connection fails
        """
        pass
    
    @abstractmethod
    async def disconnect(self) -> None:
        """Close connection with the ERP."""
        pass
    
    @abstractmethod
    async def health_check(self) -> bool:
        """
        Verify the ERP connection is healthy.
        
        Returns:
            True if ERP responds correctly
        """
        pass
    
    # ==================== PURCHASE ORDERS ====================
    
    @abstractmethod
    async def get_purchase_order(self, po_number: str) -> dict | None:
        """
        Get a Purchase Order by number.
        
        Args:
            po_number: PO number/ID
            
        Returns:
            Dict with PO data if found, None otherwise
            
        Raises:
            ERPConnectionError: If connection error
        """
        pass
    
    @abstractmethod
    async def search_purchase_orders(
        self,
        vendor_id: str | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
        status: str | None = None,
        limit: int = 100,
    ) -> list[dict]:
        """
        Search purchase orders with filters.
        
        Returns:
            List of PO dicts
        """
        pass
    
    @abstractmethod
    async def update_purchase_order_status(
        self,
        po_number: str,
        new_status: str,
        notes: str | None = None,
    ) -> bool:
        """
        Update PO status.
        
        Returns:
            True if successful
        """
        pass
    
    # ==================== INVOICES ====================
    
    @abstractmethod
    async def get_invoice(self, invoice_number: str) -> dict | None:
        """
        Get an invoice by number.
        
        Returns:
            Dict with invoice data if found
        """
        pass
    
    @abstractmethod
    async def create_invoice(
        self,
        invoice_data: dict,
        po_reference: str | None = None,
    ) -> str:
        """
        Create/register an invoice in the ERP.
        
        Returns:
            ID/number of created invoice
        """
        pass
    
    @abstractmethod
    async def check_duplicate_invoice(
        self,
        invoice_number: str,
        vendor_id: str,
    ) -> bool:
        """
        Check if invoice already exists.
        
        Returns:
            True if duplicate exists
        """
        pass
    
    # ==================== VENDORS ====================
    
    @abstractmethod
    async def get_vendor(self, vendor_id: str) -> dict | None:
        """
        Get vendor information.
        
        Returns:
            Dict with vendor data
        """
        pass
    
    # ==================== CONTEXT MANAGER ====================
    
    async def __aenter__(self) -> "BaseERPConnector":
        """Async context manager entry."""
        await self.connect()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        """Async context manager exit."""
        await self.disconnect()
    
    # ==================== UTILITIES ====================
    
    def map_field(self, erp_field: str) -> str:
        """
        Map an ERP field name to PROCTOR field name.
        
        Uses field_mappings from config.
        """
        return self.config.field_mappings.get(erp_field, erp_field)
    
    @property
    def is_connected(self) -> bool:
        """Check if currently connected."""
        return self._connected
