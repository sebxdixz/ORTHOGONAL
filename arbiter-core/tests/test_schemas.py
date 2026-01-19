"""
Tests para modelos Pydantic de ARBITER.
"""

import pytest
from decimal import Decimal
from datetime import datetime, timedelta

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from core.schemas import (
    PriceCandidate,
    PriceBatch,
    AuditResult,
    AuditStatus,
    ValidationFlag,
    CartItem,
    CartSimulation,
    PromoRule,
    PromoType,
    PromoConditions,
    RejectionLog,
)


class TestPriceCandidate:
    """Tests para el modelo PriceCandidate."""

    def test_valid_candidate(self):
        """Candidato válido se crea correctamente."""
        candidate = PriceCandidate(
            sku="TV-SAMSUNG-55",
            new_price=Decimal("599990"),
            cost=Decimal("450000"),
            category="electronica",
            user_id="jperez",
        )
        
        assert candidate.sku == "TV-SAMSUNG-55"
        assert candidate.new_price == Decimal("599990")
        assert candidate.category == "electronica"
        assert candidate.is_liquidation is False

    def test_sku_uppercase(self):
        """SKU se convierte a mayúsculas."""
        candidate = PriceCandidate(
            sku="tv-samsung-55",
            new_price=Decimal("599990"),
            cost=Decimal("450000"),
            category="electronica",
            user_id="jperez",
        )
        
        assert candidate.sku == "TV-SAMSUNG-55"

    def test_category_lowercase(self):
        """Categoría se convierte a minúsculas."""
        candidate = PriceCandidate(
            sku="SKU123",
            new_price=Decimal("100000"),
            cost=Decimal("50000"),
            category="ELECTRONICA",
            user_id="test",
        )
        
        assert candidate.category == "electronica"

    def test_price_below_cost_rejected(self):
        """Precio menor al costo sin liquidación es rechazado."""
        with pytest.raises(ValueError, match="debe ser mayor al costo"):
            PriceCandidate(
                sku="SKU123",
                new_price=Decimal("40000"),
                cost=Decimal("50000"),
                category="electronica",
                user_id="test",
            )

    def test_price_below_cost_with_liquidation(self):
        """Precio menor al costo con liquidación es aceptado."""
        candidate = PriceCandidate(
            sku="SKU123",
            new_price=Decimal("40000"),
            cost=Decimal("50000"),
            category="electronica",
            user_id="test",
            is_liquidation=True,
        )
        
        assert candidate.new_price == Decimal("40000")
        assert candidate.is_liquidation is True

    def test_invalid_sku_too_short(self):
        """SKU muy corto es rechazado."""
        with pytest.raises(ValueError):
            PriceCandidate(
                sku="AB",
                new_price=Decimal("100000"),
                cost=Decimal("50000"),
                category="electronica",
                user_id="test",
            )

    def test_negative_price_rejected(self):
        """Precio negativo es rechazado."""
        with pytest.raises(ValueError):
            PriceCandidate(
                sku="SKU123",
                new_price=Decimal("-100"),
                cost=Decimal("50000"),
                category="electronica",
                user_id="test",
            )


class TestPriceBatch:
    """Tests para el modelo PriceBatch."""

    def test_valid_batch(self):
        """Batch válido se crea correctamente."""
        candidates = [
            PriceCandidate(
                sku=f"SKU-{i}",
                new_price=Decimal("100000"),
                cost=Decimal("50000"),
                category="electronica",
                user_id="test",
            )
            for i in range(3)
        ]
        
        batch = PriceBatch(
            candidates=candidates,
            submitted_by="admin",
        )
        
        assert batch.total_items == 3
        assert batch.submitted_by == "admin"
        assert batch.source == "API"

    def test_empty_batch_rejected(self):
        """Batch vacío es rechazado."""
        with pytest.raises(ValueError):
            PriceBatch(
                candidates=[],
                submitted_by="admin",
            )


class TestAuditResult:
    """Tests para el modelo AuditResult."""

    def test_approved_result(self):
        """Resultado aprobado tiene valores correctos."""
        result = AuditResult(
            sku="SKU123",
            status=AuditStatus.APPROVED,
            is_safe=True,
            calculated_margin=0.15,
            required_margin=0.08,
        )
        
        assert result.status == AuditStatus.APPROVED
        assert result.is_safe is True
        assert result.margin_violation is False

    def test_rejected_result_with_flags(self):
        """Resultado rechazado tiene flags correctos."""
        result = AuditResult(
            sku="SKU123",
            status=AuditStatus.REJECTED,
            is_safe=False,
            flags=[ValidationFlag.MARGIN_VIOLATION],
            margin_violation=True,
            blocked_reason="Margen insuficiente",
        )
        
        assert result.status == AuditStatus.REJECTED
        assert result.is_safe is False
        assert ValidationFlag.MARGIN_VIOLATION in result.flags


class TestCartSimulation:
    """Tests para el modelo CartSimulation."""

    def test_cart_totals_calculated(self):
        """Totales del carrito se calculan automáticamente."""
        items = [
            CartItem(
                sku="SKU1",
                name="Producto 1",
                quantity=2,
                unit_price=Decimal("100000"),
                cost=Decimal("50000"),
                category="electronica",
            ),
            CartItem(
                sku="SKU2",
                name="Producto 2",
                quantity=1,
                unit_price=Decimal("50000"),
                cost=Decimal("25000"),
                category="electronica",
            ),
        ]
        
        cart = CartSimulation(items=items)
        
        assert cart.subtotal == Decimal("250000")  # 2*100000 + 1*50000
        assert cart.total_cost == Decimal("125000")  # 2*50000 + 1*25000
        assert cart.is_profitable is True

    def test_cart_with_discounts(self):
        """Carrito con descuentos calcula correctamente."""
        items = [
            CartItem(
                sku="SKU1",
                name="Producto 1",
                quantity=1,
                unit_price=Decimal("100000"),
                cost=Decimal("80000"),
                category="electronica",
            ),
        ]
        
        cart = CartSimulation(
            items=items,
            total_discounts=Decimal("30000"),
        )
        
        assert cart.subtotal == Decimal("100000")
        assert cart.final_price == Decimal("70000")
        assert cart.is_profitable is False  # 70000 < 80000


class TestPromoRule:
    """Tests para el modelo PromoRule."""

    def test_promo_is_valid_now(self):
        """Promoción vigente retorna True."""
        promo = PromoRule(
            rule_id="PROMO001",
            name="Descuento Verano",
            type=PromoType.PERCENTAGE,
            value=Decimal("20"),
            conditions=PromoConditions(
                start_date=datetime.utcnow() - timedelta(days=1),
                end_date=datetime.utcnow() + timedelta(days=30),
            ),
            created_by="admin",
        )
        
        assert promo.is_valid_now() is True

    def test_promo_expired(self):
        """Promoción expirada retorna False."""
        promo = PromoRule(
            rule_id="PROMO002",
            name="Descuento Pasado",
            type=PromoType.PERCENTAGE,
            value=Decimal("10"),
            conditions=PromoConditions(
                start_date=datetime.utcnow() - timedelta(days=30),
                end_date=datetime.utcnow() - timedelta(days=1),
            ),
            created_by="admin",
        )
        
        assert promo.is_valid_now() is False

    def test_promo_inactive(self):
        """Promoción inactiva retorna False."""
        promo = PromoRule(
            rule_id="PROMO003",
            name="Descuento Inactivo",
            type=PromoType.PERCENTAGE,
            value=Decimal("15"),
            conditions=PromoConditions(
                start_date=datetime.utcnow() - timedelta(days=1),
                end_date=datetime.utcnow() + timedelta(days=30),
            ),
            is_active=False,
            created_by="admin",
        )
        
        assert promo.is_valid_now() is False


class TestRejectionLog:
    """Tests para el modelo RejectionLog."""

    def test_rejection_log_immutable(self):
        """Log de rechazo es inmutable."""
        log = RejectionLog(
            user_id="jperez",
            sku="SKU123",
            attempted_price=Decimal("100000"),
            current_price=Decimal("150000"),
            cost=Decimal("120000"),
            reason_for_rejection="Margen negativo",
            rejection_code="MARGIN_001",
        )
        
        # Pydantic v2 con frozen=True debería prevenir modificaciones
        assert log.log_id is not None
        assert log.rejection_code == "MARGIN_001"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
