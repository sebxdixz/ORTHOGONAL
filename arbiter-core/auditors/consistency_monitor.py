"""
ARBITER Consistency Monitor
Módulo 2: Monitoreo de consistencia de precios entre canales.
"""

import asyncio
from decimal import Decimal
from datetime import datetime
from typing import Optional
import logging

from core.config import settings, ALERT_ROUTING
from core.schemas import (
    PriceLeak,
    LeakSeverity,
    ConsistencyReport,
    AlertPayload,
    AlertChannel,
)

logger = logging.getLogger(__name__)


class PriceRecord:
    """Registro de precio obtenido de un canal."""
    
    def __init__(
        self,
        sku: str,
        price: Decimal,
        source: str,
        timestamp: Optional[datetime] = None,
        available: bool = True,
        promo_price: Optional[Decimal] = None,
    ):
        self.sku = sku
        self.price = price
        self.source = source
        self.timestamp = timestamp or datetime.utcnow()
        self.available = available
        self.promo_price = promo_price


class ConsistencyMonitor:
    """
    Monitorea consistencia de precios entre ERP, Web y POS.
    Ejecuta cada 10 minutos via CRON job.
    """

    TOLERANCE = settings.PRICE_TOLERANCE_PERCENT  # 0.1%

    def __init__(
        self,
        erp_connector=None,
        web_scraper=None,
        pos_connector=None,
        notifier=None,
    ):
        """
        Args:
            erp_connector: Conector al sistema ERP.
            web_scraper: Scraper para e-commerce.
            pos_connector: Conector al sistema POS.
            notifier: Sistema de notificaciones.
        """
        self.erp_connector = erp_connector
        self.web_scraper = web_scraper
        self.pos_connector = pos_connector
        self.notifier = notifier

    async def check_sku(self, sku: str) -> ConsistencyReport:
        """
        Verifica consistencia de precio para un SKU específico.
        
        Returns:
            ConsistencyReport con discrepancias encontradas.
        """
        discrepancies: list[PriceLeak] = []
        
        # Obtener precios de cada canal
        erp_price = await self._fetch_erp_price(sku)
        web_price = await self._fetch_web_price(sku)
        pos_price = await self._fetch_pos_price(sku)
        
        # Comparar Web vs ERP (CRÍTICO)
        if erp_price and web_price:
            leak = self._compare_prices(
                sku=sku,
                price_a=web_price.price,
                price_b=erp_price.price,
                source_a="WEB",
                source_b="ERP",
                leak_type="WEB_ERP_MISMATCH",
            )
            if leak:
                discrepancies.append(leak)
        
        # Comparar POS vs ERP
        if erp_price and pos_price:
            leak = self._compare_prices(
                sku=sku,
                price_a=pos_price.price,
                price_b=erp_price.price,
                source_a="POS",
                source_b="ERP",
                leak_type="POS_ERP_MISMATCH",
            )
            if leak:
                discrepancies.append(leak)
        
        # Comparar Web vs POS
        if web_price and pos_price:
            leak = self._compare_prices(
                sku=sku,
                price_a=web_price.price,
                price_b=pos_price.price,
                source_a="WEB",
                source_b="POS",
                leak_type="WEB_POS_MISMATCH",
            )
            if leak:
                discrepancies.append(leak)
        
        critical_count = sum(1 for d in discrepancies if d.severity == LeakSeverity.CRITICAL)
        high_count = sum(1 for d in discrepancies if d.severity == LeakSeverity.HIGH)
        
        report = ConsistencyReport(
            skus_checked=1,
            discrepancies_found=len(discrepancies),
            discrepancies=discrepancies,
            critical_count=critical_count,
            high_count=high_count,
        )
        
        # Enviar alertas si hay discrepancias críticas
        if report.has_critical and self.notifier:
            await self._send_critical_alert(report)
        
        return report

    async def check_batch(self, skus: list[str]) -> ConsistencyReport:
        """
        Verifica consistencia para un lote de SKUs.
        """
        all_discrepancies: list[PriceLeak] = []
        
        # Ejecutar checks en paralelo
        tasks = [self.check_sku(sku) for sku in skus]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        for result in results:
            if isinstance(result, ConsistencyReport):
                all_discrepancies.extend(result.discrepancies)
            elif isinstance(result, Exception):
                logger.error(f"Error en check de SKU: {result}")
        
        critical_count = sum(1 for d in all_discrepancies if d.severity == LeakSeverity.CRITICAL)
        high_count = sum(1 for d in all_discrepancies if d.severity == LeakSeverity.HIGH)
        
        return ConsistencyReport(
            skus_checked=len(skus),
            discrepancies_found=len(all_discrepancies),
            discrepancies=all_discrepancies,
            critical_count=critical_count,
            high_count=high_count,
        )

    async def run_scheduled_check(self) -> ConsistencyReport:
        """
        Ejecuta el check programado (CRON).
        Prioriza SKUs por importancia.
        """
        # TODO: Obtener lista de SKUs a verificar
        # Por ahora retorna reporte vacío
        logger.info("Ejecutando check de consistencia programado...")
        
        # Aquí se implementaría la lógica para:
        # 1. Obtener top 100 SKUs por ventas
        # 2. Obtener SKUs con cambios recientes
        # 3. Ejecutar check_batch
        
        return ConsistencyReport(
            skus_checked=0,
            discrepancies_found=0,
            discrepancies=[],
        )

    def _compare_prices(
        self,
        sku: str,
        price_a: Decimal,
        price_b: Decimal,
        source_a: str,
        source_b: str,
        leak_type: str,
    ) -> Optional[PriceLeak]:
        """
        Compara dos precios y retorna PriceLeak si hay discrepancia.
        """
        if price_b == 0:
            return None
        
        delta = price_a - price_b
        delta_pct = float(abs(delta) / price_b)
        
        if delta_pct <= self.TOLERANCE:
            return None
        
        # Determinar severidad
        if leak_type == "WEB_ERP_MISMATCH":
            severity = LeakSeverity.CRITICAL  # Web visible al cliente
        elif delta_pct > 0.10:  # >10% de diferencia
            severity = LeakSeverity.HIGH
        elif delta_pct > 0.05:  # >5% de diferencia
            severity = LeakSeverity.MEDIUM
        else:
            severity = LeakSeverity.LOW
        
        return PriceLeak(
            sku=sku,
            type=leak_type,
            severity=severity,
            erp_price=price_b if source_b == "ERP" else (price_a if source_a == "ERP" else None),
            web_price=price_a if source_a == "WEB" else (price_b if source_b == "WEB" else None),
            pos_price=price_a if source_a == "POS" else (price_b if source_b == "POS" else None),
            delta=delta,
            delta_percentage=delta_pct * 100,
        )

    async def _fetch_erp_price(self, sku: str) -> Optional[PriceRecord]:
        """Obtiene precio del ERP."""
        if not self.erp_connector:
            return None
        
        try:
            return await self.erp_connector.fetch_price(sku)
        except Exception as e:
            logger.error(f"Error fetching ERP price for {sku}: {e}")
            return None

    async def _fetch_web_price(self, sku: str) -> Optional[PriceRecord]:
        """Obtiene precio del e-commerce."""
        if not self.web_scraper:
            return None
        
        try:
            return await self.web_scraper.scrape_price(sku)
        except Exception as e:
            logger.error(f"Error scraping web price for {sku}: {e}")
            return None

    async def _fetch_pos_price(self, sku: str) -> Optional[PriceRecord]:
        """Obtiene precio del POS."""
        if not self.pos_connector:
            return None
        
        try:
            return await self.pos_connector.fetch_price(sku)
        except Exception as e:
            logger.error(f"Error fetching POS price for {sku}: {e}")
            return None

    async def _send_critical_alert(self, report: ConsistencyReport) -> None:
        """Envía alerta crítica por discrepancia de precios."""
        if not self.notifier:
            return
        
        critical_leaks = [d for d in report.discrepancies if d.severity == LeakSeverity.CRITICAL]
        
        for leak in critical_leaks:
            alert = AlertPayload(
                title=f"🚨 PRICE LEAK DETECTADO: {leak.sku}",
                message=(
                    f"Discrepancia de precio detectada:\n"
                    f"• SKU: {leak.sku}\n"
                    f"• Tipo: {leak.type}\n"
                    f"• Web: ${leak.web_price:,.0f}\n"
                    f"• ERP: ${leak.erp_price:,.0f}\n"
                    f"• Delta: {leak.delta_percentage:.2f}%\n\n"
                    f"⚠️ ACCIÓN REQUERIDA: Corregir precio en Web en < 5 min"
                ),
                severity=LeakSeverity.CRITICAL,
                source="CONSISTENCY_MONITOR",
                channels=[AlertChannel.SLACK, AlertChannel.EMAIL, AlertChannel.SMS],
                metadata={
                    "sku": leak.sku,
                    "leak_id": leak.leak_id,
                    "delta": float(leak.delta),
                },
            )
            
            await self.notifier.send(alert)
