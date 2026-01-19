"""
ARBITER Web Scraper
Herramienta LangGraph para extraer precios del e-commerce propio.
"""

from decimal import Decimal
from datetime import datetime
from typing import Optional
import logging
import re

from core.config import settings

logger = logging.getLogger(__name__)


class WebPriceRecord:
    """Registro de precio extraído del e-commerce."""
    
    def __init__(
        self,
        sku: str,
        price: Decimal,
        promo_price: Optional[Decimal] = None,
        currency: str = "CLP",
        timestamp: Optional[datetime] = None,
        available: bool = True,
        url: Optional[str] = None,
    ):
        self.sku = sku
        self.price = price
        self.promo_price = promo_price
        self.currency = currency
        self.timestamp = timestamp or datetime.utcnow()
        self.available = available
        self.url = url
    
    @property
    def effective_price(self) -> Decimal:
        """Retorna el precio efectivo (promo si existe, sino regular)."""
        return self.promo_price if self.promo_price else self.price


class WebScraper:
    """
    Scraper para extraer precios del e-commerce propio.
    Usa Playwright headless para renderizar JavaScript.
    """

    def __init__(
        self,
        base_url: Optional[str] = None,
        headless: bool = True,
        timeout_ms: int = 30000,
    ):
        self.base_url = base_url or settings.WEB_BASE_URL
        self.headless = headless if headless is not None else settings.SCRAPER_HEADLESS
        self.timeout_ms = timeout_ms or settings.SCRAPER_TIMEOUT_MS
        
        self._browser = None
        self._page = None

    async def scrape_price(self, sku: str) -> Optional[WebPriceRecord]:
        """
        Extrae el precio de un producto del e-commerce.
        
        Args:
            sku: Código único del producto.
            
        Returns:
            WebPriceRecord con precio regular y promocional.
        """
        if not self.base_url:
            logger.warning("WEB_BASE_URL no configurado")
            return None
        
        try:
            from playwright.async_api import async_playwright
            
            async with async_playwright() as p:
                browser = await p.chromium.launch(headless=self.headless)
                page = await browser.new_page()
                
                url = self._build_product_url(sku)
                
                await page.goto(url, timeout=self.timeout_ms)
                
                # Esperar a que cargue el precio
                await page.wait_for_load_state("networkidle", timeout=self.timeout_ms)
                
                record = await self._extract_price(page, sku, url)
                
                await browser.close()
                
                return record
                
        except ImportError:
            logger.error("Playwright no instalado. Ejecutar: pip install playwright && playwright install")
            return None
            
        except Exception as e:
            logger.error(f"Error scraping price for {sku}: {e}")
            return None

    def _build_product_url(self, sku: str) -> str:
        """Construye la URL del producto."""
        # Ajustar según estructura del e-commerce
        return f"{self.base_url}/producto/{sku}"

    async def _extract_price(
        self,
        page,
        sku: str,
        url: str,
    ) -> Optional[WebPriceRecord]:
        """
        Extrae el precio del DOM de la página.
        
        Nota: Los selectores deben ajustarse según el e-commerce específico.
        """
        try:
            # Selectores comunes (ajustar según sitio)
            price_selectors = [
                '[data-price]',
                '.product-price',
                '.price-box .price',
                '#product-price',
                '[itemprop="price"]',
            ]
            
            promo_selectors = [
                '.promo-price',
                '.sale-price',
                '.special-price',
                '[data-promo-price]',
            ]
            
            availability_selectors = [
                '.out-of-stock',
                '.unavailable',
                '[data-available="false"]',
            ]
            
            # Buscar precio regular
            regular_price = None
            for selector in price_selectors:
                try:
                    element = await page.query_selector(selector)
                    if element:
                        text = await element.text_content()
                        regular_price = self._parse_price(text)
                        if regular_price:
                            break
                except:
                    continue
            
            if not regular_price:
                logger.warning(f"No se encontró precio para SKU {sku}")
                return None
            
            # Buscar precio promocional
            promo_price = None
            for selector in promo_selectors:
                try:
                    element = await page.query_selector(selector)
                    if element:
                        text = await element.text_content()
                        promo_price = self._parse_price(text)
                        if promo_price:
                            break
                except:
                    continue
            
            # Verificar disponibilidad
            available = True
            for selector in availability_selectors:
                try:
                    element = await page.query_selector(selector)
                    if element:
                        available = False
                        break
                except:
                    continue
            
            return WebPriceRecord(
                sku=sku,
                price=regular_price,
                promo_price=promo_price,
                available=available,
                url=url,
            )
            
        except Exception as e:
            logger.error(f"Error extracting price from DOM: {e}")
            return None

    def _parse_price(self, text: str) -> Optional[Decimal]:
        """
        Parsea un string de precio a Decimal.
        
        Ejemplos:
        - "$599.990" → 599990
        - "599990" → 599990
        - "$1.234.567" → 1234567
        """
        if not text:
            return None
        
        # Remover caracteres no numéricos excepto coma y punto
        text = text.strip()
        
        # Extraer solo números
        numbers = re.sub(r'[^\d]', '', text)
        
        if not numbers:
            return None
        
        try:
            return Decimal(numbers)
        except:
            return None


# Instancia global
_scraper: Optional[WebScraper] = None


def get_web_scraper() -> WebScraper:
    """Obtiene o crea la instancia del scraper."""
    global _scraper
    if _scraper is None:
        _scraper = WebScraper()
    return _scraper


async def scrape_web_price(sku: str) -> Optional[WebPriceRecord]:
    """
    LangGraph Tool: Extrae precio del e-commerce.
    
    Args:
        sku: Código único del producto.
        
    Returns:
        WebPriceRecord con precio regular y promocional.
    """
    scraper = get_web_scraper()
    return await scraper.scrape_price(sku)
