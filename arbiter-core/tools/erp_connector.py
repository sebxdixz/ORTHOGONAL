"""
ARBITER ERP Connector
Herramienta LangGraph para consultar precios en el sistema ERP.
"""

import asyncio
from decimal import Decimal
from datetime import datetime
from typing import Optional
import logging
import httpx

from core.config import settings

logger = logging.getLogger(__name__)


class PriceRecord:
    """Registro de precio obtenido del ERP."""
    
    def __init__(
        self,
        sku: str,
        price: Decimal,
        cost: Decimal,
        currency: str = "CLP",
        timestamp: Optional[datetime] = None,
        available: bool = True,
    ):
        self.sku = sku
        self.price = price
        self.cost = cost
        self.currency = currency
        self.timestamp = timestamp or datetime.utcnow()
        self.available = available


class ERPConnector:
    """
    Conector al sistema ERP (SAP/Oracle/Custom).
    Implementa retry logic y caching.
    """

    def __init__(
        self,
        base_url: Optional[str] = None,
        api_key: Optional[str] = None,
        timeout: int = 30,
    ):
        self.base_url = base_url or settings.ERP_API_URL
        self.api_key = api_key or settings.ERP_API_KEY
        self.timeout = timeout or settings.ERP_TIMEOUT_SECONDS
        
        # Cache simple en memoria (TTL: 5 min)
        self._cache: dict[str, tuple[PriceRecord, datetime]] = {}
        self._cache_ttl_seconds = 300

    async def fetch_price(self, sku: str) -> Optional[PriceRecord]:
        """
        Consulta el precio de un SKU en el ERP.
        
        Args:
            sku: Código único del producto.
            
        Returns:
            PriceRecord con precio y costo, o None si no se encuentra.
        """
        # Verificar cache
        cached = self._get_from_cache(sku)
        if cached:
            logger.debug(f"Cache hit para SKU {sku}")
            return cached
        
        if not self.base_url:
            logger.warning("ERP_API_URL no configurado")
            return None
        
        try:
            record = await self._fetch_from_api(sku)
            if record:
                self._set_cache(sku, record)
            return record
            
        except Exception as e:
            logger.error(f"Error fetching ERP price for {sku}: {e}")
            return None

    async def _fetch_from_api(self, sku: str) -> Optional[PriceRecord]:
        """Realiza la consulta HTTP al ERP."""
        url = f"{self.base_url}/prices/{sku}"
        headers = {}
        
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            for attempt in range(3):  # Retry hasta 3 veces
                try:
                    response = await client.get(url, headers=headers)
                    
                    if response.status_code == 404:
                        logger.warning(f"SKU {sku} no encontrado en ERP")
                        return None
                    
                    response.raise_for_status()
                    data = response.json()
                    
                    return PriceRecord(
                        sku=sku,
                        price=Decimal(str(data.get("price", 0))),
                        cost=Decimal(str(data.get("cost", 0))),
                        currency=data.get("currency", "CLP"),
                        available=data.get("available", True),
                    )
                    
                except httpx.HTTPStatusError as e:
                    logger.error(f"HTTP error {e.response.status_code} for SKU {sku}")
                    if attempt == 2:
                        raise
                    await asyncio.sleep(2 ** attempt)  # Exponential backoff
                    
                except httpx.RequestError as e:
                    logger.error(f"Request error for SKU {sku}: {e}")
                    if attempt == 2:
                        raise
                    await asyncio.sleep(2 ** attempt)
        
        return None

    def _get_from_cache(self, sku: str) -> Optional[PriceRecord]:
        """Obtiene un registro del cache si no ha expirado."""
        if sku not in self._cache:
            return None
        
        record, cached_at = self._cache[sku]
        elapsed = (datetime.utcnow() - cached_at).total_seconds()
        
        if elapsed > self._cache_ttl_seconds:
            del self._cache[sku]
            return None
        
        return record

    def _set_cache(self, sku: str, record: PriceRecord) -> None:
        """Guarda un registro en cache."""
        self._cache[sku] = (record, datetime.utcnow())

    def clear_cache(self) -> None:
        """Limpia el cache completo."""
        self._cache.clear()


# Instancia global para usar como tool
_connector: Optional[ERPConnector] = None


def get_erp_connector() -> ERPConnector:
    """Obtiene o crea la instancia del conector."""
    global _connector
    if _connector is None:
        _connector = ERPConnector()
    return _connector


async def fetch_erp_price(sku: str) -> Optional[PriceRecord]:
    """
    LangGraph Tool: Consulta precio en ERP.
    
    Args:
        sku: Código único del producto.
        
    Returns:
        PriceRecord con precio y costo.
    """
    connector = get_erp_connector()
    return await connector.fetch_price(sku)
