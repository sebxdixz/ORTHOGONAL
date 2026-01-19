"""
ARBITER Chaos Monkey
Módulo 3: Simulación de checkout para detectar márgenes negativos.
"""

import random
from decimal import Decimal
from datetime import datetime
from typing import Optional
import logging

from core.config import settings
from core.schemas import (
    CartItem,
    CartSimulation,
    MarginViolation,
    ChaosReport,
    PromoRule,
    AlertPayload,
    LeakSeverity,
    AlertChannel,
)

logger = logging.getLogger(__name__)


class ChaosMonkey:
    """
    Promo Chaos Monkey: Rompe el sistema antes que el cliente lo haga.
    
    Genera combinaciones extremas de descuentos para detectar
    precios negativos o bajo costo.
    """

    def __init__(
        self,
        promo_engine=None,
        cart_generator=None,
        price_calculator=None,
        notifier=None,
        promo_repository=None,
    ):
        """
        Args:
            promo_engine: Motor de promociones.
            cart_generator: Generador de carritos aleatorios.
            price_calculator: Calculadora de precios finales.
            notifier: Sistema de notificaciones.
            promo_repository: Repositorio para desactivar promos.
        """
        self.promo_engine = promo_engine
        self.cart_generator = cart_generator
        self.price_calculator = price_calculator
        self.notifier = notifier
        self.promo_repository = promo_repository
        
        self.n_simulations = settings.CHAOS_SIMULATIONS

    def run_chaos_test(
        self,
        active_promos: Optional[list[PromoRule]] = None,
        n_simulations: Optional[int] = None,
    ) -> ChaosReport:
        """
        Ejecuta prueba de caos con N simulaciones.
        
        Args:
            active_promos: Lista de promociones activas a probar.
            n_simulations: Número de simulaciones (default: 100).
            
        Returns:
            ChaosReport con violaciones encontradas.
        """
        n_sims = n_simulations or self.n_simulations
        
        # Obtener promociones activas si no se proporcionan
        if active_promos is None and self.promo_engine:
            active_promos = self.promo_engine.get_active_promos()
        
        active_promos = active_promos or []
        
        logger.info(
            f"Iniciando Chaos Test: {n_sims} simulaciones, "
            f"{len(active_promos)} promos activas"
        )
        
        violations: list[MarginViolation] = []
        total_margin = Decimal("0")
        products_tested: set[str] = set()
        
        for i in range(n_sims):
            # Generar carrito aleatorio
            cart = self._generate_random_cart()
            
            for item in cart.items:
                products_tested.add(item.sku)
            
            # Obtener promos aplicables
            applicable_promos = self._get_applicable_promos(cart, active_promos)
            
            # Aplicar TODAS las promos stackeables (worst case scenario)
            final_cart = self._apply_all_promos(cart, applicable_promos)
            
            # Verificar margen por item
            for item in final_cart.items:
                final_price = self._get_item_final_price(item, final_cart)
                
                if final_price < item.cost:
                    loss = item.cost - final_price
                    
                    violation = MarginViolation(
                        simulation_id=final_cart.simulation_id,
                        sku=item.sku,
                        original_price=item.unit_price,
                        final_price=final_price,
                        cost=item.cost,
                        loss_per_unit=loss,
                        promos_applied=[p.rule_id for p in applicable_promos],
                        severity="CRITICAL" if loss > item.cost * Decimal("0.1") else "WARNING",
                    )
                    violations.append(violation)
            
            if final_cart.is_profitable:
                total_margin += final_cart.margin
        
        # Calcular métricas
        avg_margin = total_margin / n_sims if n_sims > 0 else Decimal("0")
        max_loss = max((v.loss_per_unit for v in violations), default=Decimal("0"))
        
        # Identificar promos problemáticas
        problematic_promos = self._identify_problematic_promos(violations)
        
        # Activar Kill Switch si hay violaciones
        kill_switch_triggered = len(violations) > 0
        promos_disabled: list[str] = []
        
        if kill_switch_triggered:
            promos_disabled = self._activate_kill_switch(problematic_promos)
        
        report = ChaosReport(
            total_simulations=n_sims,
            products_tested=len(products_tested),
            promos_tested=len(active_promos),
            violations_found=len(violations),
            violations=violations,
            kill_switch_triggered=kill_switch_triggered,
            promos_disabled=promos_disabled,
            max_loss_detected=max_loss,
            avg_margin_tested=avg_margin,
        )
        
        # Notificar si hay violaciones
        if violations and self.notifier:
            self._send_violation_alert(report)
        
        logger.info(
            f"Chaos Test completado: {len(violations)} violaciones, "
            f"Kill Switch: {kill_switch_triggered}"
        )
        
        return report

    def _generate_random_cart(self) -> CartSimulation:
        """Genera un carrito de compra aleatorio."""
        if self.cart_generator:
            return self.cart_generator.generate()
        
        # Generación básica si no hay generator
        n_items = random.randint(1, settings.CHAOS_MAX_ITEMS_PER_CART)
        
        items = []
        for _ in range(n_items):
            item = CartItem(
                sku=f"SKU-{random.randint(1000, 9999)}",
                name=f"Producto Test {random.randint(1, 100)}",
                quantity=random.randint(1, 5),
                unit_price=Decimal(random.randint(10000, 1000000)),
                cost=Decimal(random.randint(5000, 500000)),
                category=random.choice([
                    "electronica", "alimentos", "vestuario", "hogar"
                ]),
            )
            items.append(item)
        
        # Agregar cupones aleatorios
        n_coupons = random.randint(0, settings.CHAOS_MAX_COUPONS)
        coupons = [f"CUPON{random.randint(1, 100)}" for _ in range(n_coupons)]
        
        # BIN bancario aleatorio
        bank_bin = random.choice([None, "411111", "550000", "340000"])
        
        return CartSimulation(
            items=items,
            applied_coupons=coupons,
            bank_bin=bank_bin,
        )

    def _get_applicable_promos(
        self,
        cart: CartSimulation,
        promos: list[PromoRule],
    ) -> list[PromoRule]:
        """Filtra promociones aplicables al carrito."""
        if self.promo_engine:
            return self.promo_engine.get_applicable(cart, promos)
        
        # Filtrado básico si no hay engine
        applicable = []
        for promo in promos:
            if not promo.is_valid_now():
                continue
            
            # Verificar condiciones básicas
            conditions = promo.conditions
            
            if conditions.min_cart_value:
                if cart.subtotal < conditions.min_cart_value:
                    continue
            
            if conditions.valid_bins and cart.bank_bin:
                if cart.bank_bin not in conditions.valid_bins:
                    continue
            
            applicable.append(promo)
        
        # Ordenar por prioridad (mayor primero)
        applicable.sort(key=lambda p: p.priority, reverse=True)
        
        return applicable

    def _apply_all_promos(
        self,
        cart: CartSimulation,
        promos: list[PromoRule],
    ) -> CartSimulation:
        """
        Aplica TODAS las promociones stackeables al carrito.
        Worst-case scenario para detectar problemas.
        """
        if self.price_calculator:
            return self.price_calculator.apply_promos(cart, promos)
        
        # Cálculo básico si no hay calculator
        total_discount = Decimal("0")
        applied_promos: list[str] = []
        
        for promo in promos:
            # Saltar si no es stackeable y ya hay descuentos
            if not promo.stackable and total_discount > 0:
                continue
            
            discount = self._calculate_promo_discount(cart, promo)
            total_discount += discount
            applied_promos.append(promo.rule_id)
        
        cart.total_discounts = total_discount
        cart.applied_promos = applied_promos
        cart.final_price = cart.subtotal - total_discount
        
        return cart

    def _calculate_promo_discount(
        self,
        cart: CartSimulation,
        promo: PromoRule,
    ) -> Decimal:
        """Calcula el descuento de una promoción."""
        from core.schemas import PromoType
        
        if promo.type == PromoType.PERCENTAGE:
            return cart.subtotal * (promo.value / Decimal("100"))
        elif promo.type == PromoType.FIXED_AMOUNT:
            return min(promo.value, cart.subtotal)
        elif promo.type == PromoType.BOGO:
            # Simplificado: descuento del item más barato
            if cart.items:
                cheapest = min(cart.items, key=lambda i: i.unit_price)
                return cheapest.unit_price
            return Decimal("0")
        else:
            return Decimal("0")

    def _get_item_final_price(
        self,
        item: CartItem,
        cart: CartSimulation,
    ) -> Decimal:
        """Calcula el precio final de un item después de descuentos."""
        if cart.subtotal == 0:
            return item.unit_price
        
        # Distribuir descuento proporcionalmente
        item_ratio = item.subtotal / cart.subtotal
        item_discount = cart.total_discounts * item_ratio
        
        return (item.subtotal - item_discount) / item.quantity

    def _identify_problematic_promos(
        self,
        violations: list[MarginViolation],
    ) -> list[str]:
        """Identifica qué promociones causan más violaciones."""
        promo_counts: dict[str, int] = {}
        
        for violation in violations:
            for promo_id in violation.promos_applied:
                promo_counts[promo_id] = promo_counts.get(promo_id, 0) + 1
        
        # Ordenar por frecuencia de aparición en violaciones
        sorted_promos = sorted(
            promo_counts.items(),
            key=lambda x: x[1],
            reverse=True
        )
        
        return [promo_id for promo_id, _ in sorted_promos]

    def _activate_kill_switch(self, promo_ids: list[str]) -> list[str]:
        """
        Desactiva promociones problemáticas.
        
        Returns:
            Lista de IDs de promociones desactivadas.
        """
        if not self.promo_repository:
            logger.warning("No hay repositorio de promos para activar Kill Switch")
            return []
        
        disabled = []
        for promo_id in promo_ids[:3]:  # Limitar a las 3 peores
            try:
                self.promo_repository.deactivate(promo_id)
                disabled.append(promo_id)
                logger.warning(f"KILL SWITCH: Promoción {promo_id} desactivada")
            except Exception as e:
                logger.error(f"Error desactivando promo {promo_id}: {e}")
        
        return disabled

    def _send_violation_alert(self, report: ChaosReport) -> None:
        """Envía alerta por violaciones de margen."""
        if not self.notifier:
            return
        
        alert = AlertPayload(
            title="🐒 CHAOS MONKEY: Violaciones de Margen Detectadas",
            message=(
                f"El Chaos Monkey encontró {report.violations_found} violaciones "
                f"en {report.total_simulations} simulaciones.\n\n"
                f"• Pérdida máxima detectada: ${report.max_loss_detected:,.0f}\n"
                f"• Promociones desactivadas: {len(report.promos_disabled)}\n"
                f"• Kill Switch: {'ACTIVADO' if report.kill_switch_triggered else 'NO'}\n\n"
                f"⚠️ Revisar configuración de promociones urgentemente."
            ),
            severity=LeakSeverity.CRITICAL,
            source="CHAOS_MONKEY",
            channels=[AlertChannel.SLACK, AlertChannel.EMAIL],
            metadata={
                "report_id": report.report_id,
                "violations": report.violations_found,
                "promos_disabled": report.promos_disabled,
            },
        )
        
        # Ejecutar async si es necesario
        import asyncio
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                asyncio.create_task(self.notifier.send(alert))
            else:
                loop.run_until_complete(self.notifier.send(alert))
        except RuntimeError:
            asyncio.run(self.notifier.send(alert))
