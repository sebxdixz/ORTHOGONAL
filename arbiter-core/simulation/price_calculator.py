"""
ARBITER Price Calculator
Calculadora de precios finales con promociones.
"""

from decimal import Decimal
from typing import Optional
import logging

from core.schemas import (
    CartSimulation,
    CartItem,
    PromoRule,
)
from .promo_engine import PromoEngine

logger = logging.getLogger(__name__)


class PriceCalculator:
    """
    Calcula precios finales aplicando promociones.
    Respeta prioridades y reglas de stacking.
    """

    def __init__(self, promo_engine: Optional[PromoEngine] = None):
        """
        Args:
            promo_engine: Motor de promociones.
        """
        self.promo_engine = promo_engine or PromoEngine()

    def calculate_final_price(
        self,
        cart: CartSimulation,
        promos: Optional[list[PromoRule]] = None,
    ) -> CartSimulation:
        """
        Calcula el precio final del carrito aplicando promociones.
        
        Estrategia:
        1. Aplicar la mejor promoción exclusiva O
        2. Aplicar todas las promociones stackeables
        
        Args:
            cart: Carrito de compra.
            promos: Promociones a considerar (None = obtener activas).
            
        Returns:
            CartSimulation con precios finales calculados.
        """
        applicable = self.promo_engine.get_applicable(cart, promos)
        
        if not applicable:
            cart.final_price = cart.subtotal
            cart.total_discounts = Decimal("0")
            return cart
        
        # Separar stackeables y exclusivas
        stackable = [p for p in applicable if p.stackable]
        exclusive = [p for p in applicable if not p.stackable]
        
        # Calcular descuento con stackeables
        stackable_discount = Decimal("0")
        for promo in stackable:
            discount = self.promo_engine.calculate_discount(promo, cart)
            stackable_discount += discount
        
        # Calcular mejor descuento exclusivo
        exclusive_discount = Decimal("0")
        best_exclusive = None
        for promo in exclusive:
            discount = self.promo_engine.calculate_discount(promo, cart)
            if discount > exclusive_discount:
                exclusive_discount = discount
                best_exclusive = promo
        
        # Elegir la mejor opción
        if exclusive_discount > stackable_discount:
            total_discount = exclusive_discount
            applied = [best_exclusive.rule_id] if best_exclusive else []
        else:
            total_discount = stackable_discount
            applied = [p.rule_id for p in stackable]
        
        # Actualizar carrito
        cart.total_discounts = min(total_discount, cart.subtotal)
        cart.final_price = cart.subtotal - cart.total_discounts
        cart.applied_promos = applied
        
        return cart

    def apply_promos(
        self,
        cart: CartSimulation,
        promos: list[PromoRule],
    ) -> CartSimulation:
        """
        Aplica TODAS las promociones proporcionadas (modo Chaos).
        Ignora reglas de exclusividad para pruebas de worst-case.
        
        Args:
            cart: Carrito de compra.
            promos: Lista de promociones a aplicar.
            
        Returns:
            CartSimulation con descuentos aplicados.
        """
        total_discount = Decimal("0")
        applied = []
        
        # Ordenar por prioridad
        sorted_promos = sorted(promos, key=lambda p: p.priority, reverse=True)
        
        for promo in sorted_promos:
            discount = self.promo_engine.calculate_discount(promo, cart)
            total_discount += discount
            applied.append(promo.rule_id)
        
        # Limitar descuento al subtotal
        cart.total_discounts = min(total_discount, cart.subtotal)
        cart.final_price = cart.subtotal - cart.total_discounts
        cart.applied_promos = applied
        
        return cart

    def calculate_item_prices(
        self,
        cart: CartSimulation,
    ) -> dict[str, Decimal]:
        """
        Calcula el precio final de cada item distribuyendo descuentos.
        
        Returns:
            Dict con SKU -> precio final por unidad.
        """
        if cart.subtotal == 0:
            return {item.sku: item.unit_price for item in cart.items}
        
        item_prices = {}
        
        for item in cart.items:
            # Distribuir descuento proporcionalmente
            item_ratio = item.subtotal / cart.subtotal
            item_discount = cart.total_discounts * item_ratio
            
            final_item_total = item.subtotal - item_discount
            final_unit_price = final_item_total / item.quantity
            
            item_prices[item.sku] = final_unit_price.quantize(Decimal("1"))
        
        return item_prices

    def validate_margins(
        self,
        cart: CartSimulation,
    ) -> dict[str, dict]:
        """
        Valida márgenes de cada item después de descuentos.
        
        Returns:
            Dict con SKU -> {final_price, cost, margin, is_profitable}.
        """
        item_prices = self.calculate_item_prices(cart)
        results = {}
        
        for item in cart.items:
            final_price = item_prices.get(item.sku, item.unit_price)
            
            if final_price > 0:
                margin = (final_price - item.cost) / final_price
            else:
                margin = Decimal("-1")
            
            results[item.sku] = {
                "final_price": final_price,
                "cost": item.cost,
                "margin": float(margin),
                "is_profitable": final_price >= item.cost,
                "loss": max(Decimal("0"), item.cost - final_price),
            }
        
        return results

    def simulate_checkout(
        self,
        cart: CartSimulation,
        promos: Optional[list[PromoRule]] = None,
    ) -> dict:
        """
        Simula un checkout completo y retorna análisis detallado.
        
        Returns:
            Dict con análisis del checkout.
        """
        # Calcular precios
        calculated_cart = self.calculate_final_price(cart, promos)
        
        # Validar márgenes
        margins = self.validate_margins(calculated_cart)
        
        # Identificar problemas
        problems = []
        for sku, data in margins.items():
            if not data["is_profitable"]:
                problems.append({
                    "sku": sku,
                    "loss": float(data["loss"]),
                    "margin": data["margin"],
                })
        
        return {
            "cart": calculated_cart,
            "subtotal": float(calculated_cart.subtotal),
            "total_discounts": float(calculated_cart.total_discounts),
            "final_price": float(calculated_cart.final_price),
            "total_cost": float(calculated_cart.total_cost),
            "is_profitable": calculated_cart.is_profitable,
            "overall_margin": float(calculated_cart.margin),
            "item_margins": margins,
            "problems": problems,
            "promos_applied": calculated_cart.applied_promos,
        }
