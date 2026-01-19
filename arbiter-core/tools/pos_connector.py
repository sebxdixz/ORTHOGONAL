"""
ARBITER POS Connector
Herramienta LangGraph para consultar precios en el sistema POS.
"""

from decimal import Decimal
from datetime import datetime
from typing import Optional
import logging
import httpx

from core.config import settings

logger = logging.getLogger(__name__)


class POSPriceRecord:
    """Registro de precio obtenido del POS."""
    
    def __init__(
        self,
        sku: str,
        price: Decimal,
        store_id: Optional[str] = None,
        store_name: Optional[str] = None,
        currency: str = "CLP",
        timestamp: Optional[datetime] = None,
        available: bool = True,
        stock: int = 0,
    ):
        self.sku = sku
        self.price = price
        self.store_id = store_id
        self.store_name = store_name
        self.currency = currency
        self.timestamp = timestamp or datetime.utcnow()
        self.available = available
        self.stock = stock


class POSConnector:
    """
    Conector al sistema POS de tiendas físicas.
    Soporta consulta por sucursal o agregación de múltiples sucursales.
    """

    def __init__(
        self,
        base_url: Optional[str] = None,
        api_key: Optional[str] = None,
        timeout: int = 30,
    ):
        self.base_url = base_url or settings.POS_API_URL
        self.api_key = api_key or settings.POS_API_KEY
        self.timeout = timeout

    async def fetch_price(
        self,
        sku: str,
        store_id: Optional[str] = None,
    ) -> Optional[POSPriceRecord]:
        """
        Consulta el precio de un SKU en el POS.
        
        Args:
            sku: Código único del producto.
            store_id: ID de sucursal específica (None = promedio de todas).
            
        Returns:
            POSPriceRecord con precio y stock.
        """
        if not self.base_url:
            logger.warning("POS_API_URL no configurado")
            return None
        
        try:
            if store_id:
                return await self._fetch_from_store(sku, store_id)
            else:
                return await self._fetch_aggregate(sku)
                
        except Exception as e:
            logger.error(f"Error fetching POS price for {sku}: {e}")
            return None

    async def _fetch_from_store(
        self,
        sku: str,
        store_id: str,
    ) -> Optional[POSPriceRecord]:
        """Consulta precio en una sucursal específica."""
        url = f"{self.base_url}/stores/{store_id}/products/{sku}"
        headers = {}
        
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.get(url, headers=headers)
            
            if response.status_code == 404:
                logger.warning(f"SKU {sku} no encontrado en tienda {store_id}")
                return None
            
            response.raise_for_status()
            data = response.json()
            
            return POSPriceRecord(
                sku=sku,
                price=Decimal(str(data.get("price", 0))),
                store_id=store_id,
                store_name=data.get("store_name"),
                available=data.get("available", True),
                stock=data.get("stock", 0),
            )

    async def _fetch_aggregate(self, sku: str) -> Optional[POSPriceRecord]:
        """
        Consulta precio agregado de todas las sucursales.
        Retorna el precio más común (moda) o promedio.
        """
        url = f"{self.base_url}/products/{sku}/prices"
        headers = {}
        
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.get(url, headers=headers)
            
            if response.status_code == 404:
                logger.warning(f"SKU {sku} no encontrado en POS")
                return None
            
            response.raise_for_status()
            data = response.json()
            
            prices = data.get("prices", [])
            
            if not prices:
                return None
            
            # Calcular precio más común
            price_counts: dict[str, int] = {}
            total_stock = 0
            
            for p in prices:
                price_str = str(p.get("price", 0))
                price_counts[price_str] = price_counts.get(price_str, 0) + 1
                total_stock += p.get("stock", 0)
            
            most_common_price = max(price_counts.items(), key=lambda x: x[1])[0]
            
            return POSPriceRecord(
                sku=sku,
                price=Decimal(most_common_price),
                store_id=None,
                store_name="AGGREGATE",
                available=total_stock > 0,
                stock=total_stock,
            )

    async def fetch_all_stores(self, sku: str) -> list[POSPriceRecord]:
        """
        Consulta precio en todas las sucursales.
        
        Returns:
            Lista de POSPriceRecord por sucursal.
        """
        if not self.base_url:
            return []
        
        url = f"{self.base_url}/products/{sku}/prices"
        headers = {}
        
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.get(url, headers=headers)
                
                if response.status_code == 404:
                    return []
                
                response.raise_for_status()
                data = response.json()
                
                records = []
                for p in data.get("prices", []):
                    records.append(POSPriceRecord(
                        sku=sku,
                        price=Decimal(str(p.get("price", 0))),
                        store_id=p.get("store_id"),
                        store_name=p.get("store_name"),
                        available=p.get("available", True),
                        stock=p.get("stock", 0),
                    ))
                
                return records
                
        except Exception as e:
            logger.error(f"Error fetching all stores for {sku}: {e}")
            return []


# Instancia global
_connector: Optional[POSConnector] = None


def get_pos_connector() -> POSConnector:
    """Obtiene o crea la instancia del conector."""
    global _connector
    if _connector is None:
        _connector = POSConnector()
    return _connector


async def fetch_pos_price(sku: str, store_id: Optional[str] = None) -> Optional[POSPriceRecord]:
    """
    LangGraph Tool: Consulta precio en POS.
    
    Args:
        sku: Código único del producto.
        store_id: ID de sucursal específica (opcional).
        
    Returns:
        POSPriceRecord con precio y stock.
    """
    connector = get_pos_connector()
    return await connector.fetch_price(sku, store_id)
