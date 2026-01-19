"""
ARBITER Cart Generator
Generador de carritos de compra aleatorios para simulación.
"""

import random
from decimal import Decimal
from typing import Optional
import logging

from core.config import settings
from core.schemas import CartItem, CartSimulation

logger = logging.getLogger(__name__)


class CartGenerator:
    """
    Genera carritos de compra aleatorios para pruebas de Chaos Monkey.
    """

    def __init__(
        self,
        product_catalog: Optional[list[dict]] = None,
        coupon_pool: Optional[list[str]] = None,
        bin_pool: Optional[list[str]] = None,
    ):
        """
        Args:
            product_catalog: Lista de productos disponibles.
            coupon_pool: Lista de códigos de cupón para testing.
            bin_pool: Lista de BINs bancarios para testing.
        """
        self.product_catalog = product_catalog or []
        self.coupon_pool = coupon_pool or self._default_coupons()
        self.bin_pool = bin_pool or self._default_bins()
        
        self.max_items = settings.CHAOS_MAX_ITEMS_PER_CART
        self.max_coupons = settings.CHAOS_MAX_COUPONS

    def generate(
        self,
        n_items: Optional[int] = None,
        n_coupons: Optional[int] = None,
        include_bin: bool = True,
    ) -> CartSimulation:
        """
        Genera un carrito aleatorio.
        
        Args:
            n_items: Número de items (random si None).
            n_coupons: Número de cupones (random si None).
            include_bin: Si incluir BIN bancario aleatorio.
            
        Returns:
            CartSimulation con items y descuentos.
        """
        # Determinar cantidad de items
        if n_items is None:
            n_items = random.randint(1, self.max_items)
        
        # Generar items
        items = self._generate_items(n_items)
        
        # Determinar cupones
        if n_coupons is None:
            n_coupons = random.randint(0, self.max_coupons)
        
        coupons = random.sample(
            self.coupon_pool,
            min(n_coupons, len(self.coupon_pool))
        )
        
        # BIN bancario
        bank_bin = None
        if include_bin and random.random() > 0.5:
            bank_bin = random.choice(self.bin_pool)
        
        cart = CartSimulation(
            items=items,
            applied_coupons=coupons,
            bank_bin=bank_bin,
        )
        
        return cart

    def generate_batch(self, n_carts: int) -> list[CartSimulation]:
        """Genera múltiples carritos."""
        return [self.generate() for _ in range(n_carts)]

    def generate_worst_case(self) -> CartSimulation:
        """
        Genera un carrito diseñado para explotar descuentos.
        
        Estrategia:
        - Máximo número de items
        - Todos los cupones disponibles
        - BIN con mayor descuento
        """
        items = self._generate_items(self.max_items)
        
        return CartSimulation(
            items=items,
            applied_coupons=self.coupon_pool[:self.max_coupons],
            bank_bin=self.bin_pool[0] if self.bin_pool else None,
        )

    def _generate_items(self, n: int) -> list[CartItem]:
        """Genera N items aleatorios."""
        items = []
        
        if self.product_catalog:
            # Usar catálogo real
            selected = random.sample(
                self.product_catalog,
                min(n, len(self.product_catalog))
            )
            for product in selected:
                items.append(CartItem(
                    sku=product["sku"],
                    name=product.get("name", product["sku"]),
                    quantity=random.randint(1, 5),
                    unit_price=Decimal(str(product["price"])),
                    cost=Decimal(str(product["cost"])),
                    category=product.get("category", "default"),
                ))
        else:
            # Generar productos ficticios
            categories = ["electronica", "alimentos", "vestuario", "hogar"]
            
            for i in range(n):
                category = random.choice(categories)
                price = self._random_price_for_category(category)
                margin = random.uniform(0.08, 0.40)
                cost = price * Decimal(str(1 - margin))
                
                items.append(CartItem(
                    sku=f"SKU-{random.randint(10000, 99999)}",
                    name=f"Producto Test {i+1}",
                    quantity=random.randint(1, 5),
                    unit_price=price,
                    cost=cost.quantize(Decimal("1")),
                    category=category,
                ))
        
        return items

    def _random_price_for_category(self, category: str) -> Decimal:
        """Genera un precio aleatorio realista para la categoría."""
        ranges = {
            "electronica": (50000, 2000000),
            "alimentos": (500, 50000),
            "vestuario": (5000, 200000),
            "hogar": (2000, 500000),
            "deportes": (5000, 300000),
            "belleza": (2000, 100000),
        }
        
        min_price, max_price = ranges.get(category, (1000, 100000))
        price = random.randint(min_price, max_price)
        
        # Redondear a números "bonitos"
        if price > 10000:
            price = round(price / 1000) * 1000
        elif price > 1000:
            price = round(price / 100) * 100
        
        return Decimal(str(price))

    def _default_coupons(self) -> list[str]:
        """Retorna lista de cupones de prueba."""
        return [
            "VERANO20",
            "PRIMERACOMPRA",
            "DESCUENTO10",
            "BLACKFRIDAY",
            "CYBERMONDAY",
            "NAVIDAD30",
            "FINDE15",
            "EXCLUSIVO25",
            "VIPCLUB",
            "NEWSLETTER5",
        ]

    def _default_bins(self) -> list[str]:
        """Retorna lista de BINs de prueba."""
        return [
            "411111",  # Visa
            "550000",  # Mastercard
            "340000",  # Amex
            "300000",  # Diners
            "520000",  # Mastercard
            "410000",  # Visa
        ]

    def load_catalog_from_db(self, db_session) -> None:
        """Carga el catálogo de productos desde la base de datos."""
        # TODO: Implementar carga desde DB
        pass

    def load_catalog_from_file(self, filepath: str) -> None:
        """Carga el catálogo de productos desde un archivo CSV/JSON."""
        import json
        import csv
        
        if filepath.endswith('.json'):
            with open(filepath, 'r') as f:
                self.product_catalog = json.load(f)
        elif filepath.endswith('.csv'):
            with open(filepath, 'r') as f:
                reader = csv.DictReader(f)
                self.product_catalog = list(reader)
        else:
            raise ValueError(f"Formato no soportado: {filepath}")
        
        logger.info(f"Cargados {len(self.product_catalog)} productos desde {filepath}")
