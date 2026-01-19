"""
ARBITER Promo Engine
Motor de evaluación de promociones.
"""

from decimal import Decimal
from datetime import datetime
from typing import Optional
import logging

from core.schemas import (
    CartSimulation,
    CartItem,
    PromoRule,
    PromoType,
)

logger = logging.getLogger(__name__)


class PromoEngine:
    """
    Motor de promociones.
    Evalúa qué promociones aplican a un carrito y las ordena por prioridad.
    """

    def __init__(self, promo_repository=None):
        """
        Args:
            promo_repository: Repositorio para obtener promociones activas.
        """
        self.promo_repository = promo_repository
        self._cached_promos: list[PromoRule] = []
        self._cache_timestamp: Optional[datetime] = None
        self._cache_ttl_seconds = 60

    def get_active_promos(self) -> list[PromoRule]:
        """
        Obtiene todas las promociones activas.
        
        Returns:
            Lista de PromoRule activas.
        """
        # Verificar cache
        if self._is_cache_valid():
            return self._cached_promos
        
        if self.promo_repository:
            promos = self.promo_repository.get_active()
        else:
            promos = []
        
        self._cached_promos = promos
        self._cache_timestamp = datetime.utcnow()
        
        return promos

    def get_applicable(
        self,
        cart: CartSimulation,
        promos: Optional[list[PromoRule]] = None,
    ) -> list[PromoRule]:
        """
        Filtra promociones aplicables al carrito.
        
        Args:
            cart: Carrito de compra.
            promos: Lista de promociones a evaluar (None = obtener activas).
            
        Returns:
            Lista de PromoRule aplicables, ordenadas por prioridad.
        """
        if promos is None:
            promos = self.get_active_promos()
        
        applicable = []
        
        for promo in promos:
            if self._is_applicable(promo, cart):
                applicable.append(promo)
        
        # Ordenar por prioridad (mayor primero)
        applicable.sort(key=lambda p: p.priority, reverse=True)
        
        return applicable

    def get_stackable_promos(
        self,
        cart: CartSimulation,
        promos: Optional[list[PromoRule]] = None,
    ) -> list[PromoRule]:
        """
        Obtiene solo las promociones stackeables aplicables.
        """
        applicable = self.get_applicable(cart, promos)
        return [p for p in applicable if p.stackable]

    def get_best_exclusive_promo(
        self,
        cart: CartSimulation,
        promos: Optional[list[PromoRule]] = None,
    ) -> Optional[PromoRule]:
        """
        Obtiene la mejor promoción exclusiva (no stackeable).
        """
        applicable = self.get_applicable(cart, promos)
        exclusive = [p for p in applicable if not p.stackable]
        
        if not exclusive:
            return None
        
        # Retornar la de mayor prioridad (ya están ordenadas)
        return exclusive[0]

    def _is_applicable(self, promo: PromoRule, cart: CartSimulation) -> bool:
        """
        Verifica si una promoción aplica al carrito.
        """
        # Verificar vigencia
        if not promo.is_valid_now():
            return False
        
        conditions = promo.conditions
        
        # Verificar valor mínimo del carrito
        if conditions.min_cart_value:
            if cart.subtotal < conditions.min_cart_value:
                return False
        
        # Verificar BIN bancario
        if conditions.valid_bins:
            if not cart.bank_bin:
                return False
            if cart.bank_bin[:6] not in conditions.valid_bins:
                return False
        
        # Verificar día de la semana
        if conditions.valid_days:
            today = datetime.utcnow().weekday()
            if today not in conditions.valid_days:
                return False
        
        # Verificar categorías
        if conditions.valid_categories:
            cart_categories = {item.category for item in cart.items}
            if not cart_categories.intersection(set(conditions.valid_categories)):
                return False
        
        # Verificar SKUs específicos
        if conditions.valid_skus:
            cart_skus = {item.sku for item in cart.items}
            if not cart_skus.intersection(set(conditions.valid_skus)):
                return False
        
        # Verificar SKUs excluidos
        if conditions.excluded_skus:
            cart_skus = {item.sku for item in cart.items}
            if cart_skus.intersection(set(conditions.excluded_skus)):
                # Hay items excluidos - verificar si quedan otros
                valid_items = [
                    item for item in cart.items 
                    if item.sku not in conditions.excluded_skus
                ]
                if not valid_items:
                    return False
        
        # Verificar cantidad mínima
        if conditions.min_quantity:
            total_qty = sum(item.quantity for item in cart.items)
            if total_qty < conditions.min_quantity:
                return False
        
        return True

    def calculate_discount(
        self,
        promo: PromoRule,
        cart: CartSimulation,
    ) -> Decimal:
        """
        Calcula el descuento de una promoción sobre el carrito.
        
        Returns:
            Monto del descuento.
        """
        if promo.applies_to == "ITEM":
            return self._calculate_item_discount(promo, cart)
        elif promo.applies_to == "CART":
            return self._calculate_cart_discount(promo, cart)
        elif promo.applies_to == "SHIPPING":
            return Decimal("0")  # No afecta precio de productos
        else:
            return Decimal("0")

    def _calculate_item_discount(
        self,
        promo: PromoRule,
        cart: CartSimulation,
    ) -> Decimal:
        """Calcula descuento a nivel de item."""
        total_discount = Decimal("0")
        
        # Filtrar items válidos para la promo
        valid_items = self._get_valid_items(promo, cart.items)
        
        for item in valid_items:
            if promo.type == PromoType.PERCENTAGE:
                discount = item.subtotal * (promo.value / Decimal("100"))
            elif promo.type == PromoType.FIXED_AMOUNT:
                discount = min(promo.value * item.quantity, item.subtotal)
            elif promo.type == PromoType.BOGO:
                # Buy One Get One: descuenta el más barato
                free_qty = item.quantity // 2
                discount = item.unit_price * free_qty
            elif promo.type == PromoType.VOLUME:
                # Descuento por volumen (ej: 3x2)
                # value = porcentaje equivalente
                discount = item.subtotal * (promo.value / Decimal("100"))
            else:
                discount = Decimal("0")
            
            total_discount += discount
        
        return total_discount

    def _calculate_cart_discount(
        self,
        promo: PromoRule,
        cart: CartSimulation,
    ) -> Decimal:
        """Calcula descuento a nivel de carrito."""
        if promo.type == PromoType.PERCENTAGE:
            return cart.subtotal * (promo.value / Decimal("100"))
        elif promo.type == PromoType.FIXED_AMOUNT:
            return min(promo.value, cart.subtotal)
        else:
            return Decimal("0")

    def _get_valid_items(
        self,
        promo: PromoRule,
        items: list[CartItem],
    ) -> list[CartItem]:
        """Filtra items válidos para una promoción."""
        conditions = promo.conditions
        valid = []
        
        for item in items:
            # Verificar categoría
            if conditions.valid_categories:
                if item.category not in conditions.valid_categories:
                    continue
            
            # Verificar SKU específico
            if conditions.valid_skus:
                if item.sku not in conditions.valid_skus:
                    continue
            
            # Verificar SKU excluido
            if conditions.excluded_skus:
                if item.sku in conditions.excluded_skus:
                    continue
            
            valid.append(item)
        
        return valid

    def _is_cache_valid(self) -> bool:
        """Verifica si el cache de promociones sigue válido."""
        if not self._cache_timestamp:
            return False
        
        elapsed = (datetime.utcnow() - self._cache_timestamp).total_seconds()
        return elapsed < self._cache_ttl_seconds

    def invalidate_cache(self) -> None:
        """Invalida el cache de promociones."""
        self._cached_promos = []
        self._cache_timestamp = None
