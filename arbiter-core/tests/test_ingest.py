"""
Tests para el módulo Ingest Guard de ARBITER.
"""

import pytest
from decimal import Decimal
from unittest.mock import Mock, patch

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from core.schemas import (
    PriceCandidate,
    PriceBatch,
    AuditStatus,
    ValidationFlag,
    PriceStats,
)
from auditors.ingest_guard import IngestGuard


class TestIngestGuard:
    """Tests para el auditor IngestGuard."""

    @pytest.fixture
    def guard(self):
        """Fixture para crear instancia de IngestGuard."""
        return IngestGuard()

    @pytest.fixture
    def valid_candidate(self):
        """Fixture para un candidato válido."""
        return PriceCandidate(
            sku="TV-SAMSUNG-55",
            new_price=Decimal("599990"),
            cost=Decimal("450000"),
            category="electronica",
            user_id="jperez",
        )

    def test_valid_price_approved(self, guard, valid_candidate):
        """Precio válido es aprobado."""
        result = guard.validate(valid_candidate)
        
        assert result.status == AuditStatus.APPROVED
        assert result.is_safe is True
        assert len(result.flags) == 0

    def test_margin_violation_detected(self, guard):
        """Violación de margen es detectada."""
        candidate = PriceCandidate(
            sku="SKU123",
            new_price=Decimal("100000"),
            cost=Decimal("95000"),  # Solo 5% margen, electronica requiere 8%
            category="electronica",
            user_id="test",
        )
        
        result = guard.validate(candidate)
        
        assert result.status == AuditStatus.REJECTED
        assert result.margin_violation is True
        assert ValidationFlag.MARGIN_VIOLATION in result.flags
        assert "margen" in result.blocked_reason.lower()

    def test_liquidation_flag_allows_negative_margin(self, guard):
        """Flag de liquidación permite margen negativo."""
        candidate = PriceCandidate(
            sku="SKU123",
            new_price=Decimal("40000"),
            cost=Decimal("50000"),
            category="electronica",
            user_id="test",
            is_liquidation=True,
        )
        
        result = guard.validate(candidate)
        
        # No debería ser rechazado por margen
        assert result.margin_violation is False or result.status != AuditStatus.REJECTED

    def test_currency_sanity_low_price_blocked(self, guard):
        """Precio sospechosamente bajo es bloqueado."""
        candidate = PriceCandidate(
            sku="REFRIGERADOR-LG",
            new_price=Decimal("990"),  # Muy bajo para electrodoméstico
            cost=Decimal("500"),
            category="electronica",
            user_id="test",
        )
        
        result = guard.validate(candidate)
        
        assert result.status == AuditStatus.REJECTED
        assert ValidationFlag.MAGNITUDE_ERROR in result.flags

    def test_currency_sanity_high_price_blocked(self, guard):
        """Precio sospechosamente alto es bloqueado."""
        candidate = PriceCandidate(
            sku="GALLETAS",
            new_price=Decimal("99000000"),  # Muy alto para alimentos
            cost=Decimal("50000000"),
            category="alimentos",
            user_id="test",
        )
        
        result = guard.validate(candidate)
        
        assert result.status == AuditStatus.REJECTED
        assert ValidationFlag.MAGNITUDE_ERROR in result.flags

    def test_historical_check_with_mock_repo(self, guard):
        """Check histórico funciona con repositorio mock."""
        # Crear mock del repositorio
        mock_repo = Mock()
        mock_repo.get_stats.return_value = PriceStats(
            sku="SKU123",
            period_days=180,
            mean=Decimal("100000"),
            std_dev=Decimal("10000"),
            min_price=Decimal("80000"),
            max_price=Decimal("120000"),
            median=Decimal("100000"),
            sample_count=50,
            last_updated=None,
        )
        
        guard_with_repo = IngestGuard(price_history_repo=mock_repo)
        
        # Precio dentro de 2σ (normal)
        candidate_normal = PriceCandidate(
            sku="SKU123",
            new_price=Decimal("115000"),  # 1.5σ del promedio
            cost=Decimal("50000"),
            category="electronica",
            user_id="test",
        )
        
        result_normal = guard_with_repo.validate(candidate_normal)
        assert result_normal.historical_anomaly is False
        
        # Precio fuera de 3σ (anomalía)
        mock_repo.get_stats.return_value = PriceStats(
            sku="SKU456",
            period_days=180,
            mean=Decimal("100000"),
            std_dev=Decimal("10000"),
            min_price=Decimal("80000"),
            max_price=Decimal("120000"),
            median=Decimal("100000"),
            sample_count=50,
            last_updated=None,
        )
        
        candidate_anomaly = PriceCandidate(
            sku="SKU456",
            new_price=Decimal("150000"),  # 5σ del promedio
            cost=Decimal("50000"),
            category="electronica",
            user_id="test",
        )
        
        result_anomaly = guard_with_repo.validate(candidate_anomaly)
        assert result_anomaly.historical_anomaly is True
        assert result_anomaly.anomaly_score > 3.0

    def test_batch_processing(self, guard):
        """Procesamiento de batch funciona correctamente."""
        candidates = [
            PriceCandidate(
                sku=f"SKU-{i}",
                new_price=Decimal("100000"),
                cost=Decimal("50000"),
                category="electronica",
                user_id="test",
            )
            for i in range(5)
        ]
        
        # Agregar un candidato inválido
        candidates.append(PriceCandidate(
            sku="SKU-INVALID",
            new_price=Decimal("100"),  # Muy bajo
            cost=Decimal("50"),
            category="electronica",
            user_id="test",
        ))
        
        batch = PriceBatch(candidates=candidates, submitted_by="test")
        result = guard.validate_batch(batch)
        
        assert result.total_processed == 6
        assert result.approved == 5
        assert result.rejected == 1

    def test_processing_time_tracked(self, guard, valid_candidate):
        """Tiempo de procesamiento es registrado."""
        result = guard.validate(valid_candidate)
        
        assert result.processing_time_ms >= 0
        assert result.processing_time_ms < 1000  # Debería ser rápido

    def test_recommendations_provided(self, guard):
        """Se proporcionan recomendaciones en caso de rechazo."""
        candidate = PriceCandidate(
            sku="SKU123",
            new_price=Decimal("100000"),
            cost=Decimal("95000"),
            category="electronica",
            user_id="test",
        )
        
        result = guard.validate(candidate)
        
        assert len(result.recommendations) > 0
        assert any("incrementar" in r.lower() for r in result.recommendations)


class TestMarginCalculations:
    """Tests específicos para cálculos de margen."""

    @pytest.fixture
    def guard(self):
        return IngestGuard()

    @pytest.mark.parametrize("category,min_margin", [
        ("electronica", 0.08),
        ("alimentos", 0.15),
        ("vestuario", 0.35),
        ("hogar", 0.20),
    ])
    def test_margin_thresholds_by_category(self, guard, category, min_margin):
        """Cada categoría tiene su umbral de margen."""
        # Calcular precio mínimo para cumplir margen
        cost = Decimal("100000")
        min_price = cost / Decimal(str(1 - min_margin))
        
        # Precio justo por encima del mínimo
        candidate_ok = PriceCandidate(
            sku="SKU-TEST",
            new_price=min_price + Decimal("1000"),
            cost=cost,
            category=category,
            user_id="test",
        )
        
        result_ok = guard.validate(candidate_ok)
        assert result_ok.margin_violation is False
        
        # Precio justo por debajo del mínimo
        candidate_fail = PriceCandidate(
            sku="SKU-TEST2",
            new_price=min_price - Decimal("1000"),
            cost=cost,
            category=category,
            user_id="test",
        )
        
        result_fail = guard.validate(candidate_fail)
        assert result_fail.margin_violation is True


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
