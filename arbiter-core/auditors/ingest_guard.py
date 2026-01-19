"""
ARBITER Ingest Guard
Módulo 1: Validación pre-procesamiento de cambios de precio.
"""

import time
from decimal import Decimal
from typing import Optional
import numpy as np
import pandas as pd

from core.config import (
    settings,
    CATEGORY_MARGINS,
    MAGNITUDE_LIMITS,
    REJECTION_CODES,
)
from core.schemas import (
    PriceCandidate,
    PriceBatch,
    AuditResult,
    BatchAuditResult,
    AuditStatus,
    ValidationFlag,
    PriceStats,
    RejectionLog,
)


class IngestGuard:
    """
    Nodo LangGraph que ejecuta validaciones secuenciales.
    Si cualquier check crítico falla → precio BLOQUEADO.
    """

    def __init__(self, price_history_repo=None, audit_log_repo=None):
        """
        Args:
            price_history_repo: Repositorio para consultar historial de precios.
            audit_log_repo: Repositorio para guardar logs de rechazo.
        """
        self.price_history_repo = price_history_repo
        self.audit_log_repo = audit_log_repo
        self.anomaly_threshold = settings.ANOMALY_THRESHOLD_SIGMA
        self.review_threshold = settings.REVIEW_THRESHOLD_SIGMA

    def validate(self, candidate: PriceCandidate) -> AuditResult:
        """
        Ejecuta todas las validaciones sobre un candidato de precio.
        
        Returns:
            AuditResult con el estado de la auditoría.
        """
        start_time = time.perf_counter()
        
        flags: list[ValidationFlag] = []
        recommendations: list[str] = []
        blocked_reason: Optional[str] = None
        
        # === Check 1: Margin Protection ===
        margin_result = self._check_margin(candidate)
        
        # === Check 2: Historical Anomaly ===
        historical_result = self._check_historical(candidate)
        
        # === Check 3: Currency/Magnitude Sanity ===
        currency_result = self._check_currency_sanity(candidate)
        
        # Agregar flags según resultados
        if not margin_result["passed"]:
            flags.append(ValidationFlag.MARGIN_VIOLATION)
            recommendations.append(margin_result.get("recommendation", ""))
            
        if not historical_result["passed"]:
            flags.append(ValidationFlag.HISTORICAL_ANOMALY)
            recommendations.append(historical_result.get("recommendation", ""))
            
        if not currency_result["passed"]:
            flags.append(ValidationFlag.MAGNITUDE_ERROR)
            recommendations.append(currency_result.get("recommendation", ""))
        
        # Determinar estado final
        is_safe = len(flags) == 0
        
        if not margin_result["passed"] and not candidate.is_liquidation:
            status = AuditStatus.REJECTED
            blocked_reason = margin_result.get("reason", REJECTION_CODES["MARGIN_001"])
        elif historical_result.get("anomaly_score", 0) > self.anomaly_threshold:
            status = AuditStatus.REJECTED
            blocked_reason = REJECTION_CODES["ANOMALY_001"]
        elif historical_result.get("anomaly_score", 0) > self.review_threshold:
            status = AuditStatus.PENDING_REVIEW
        elif not currency_result["passed"]:
            status = AuditStatus.REJECTED
            blocked_reason = currency_result.get("reason", REJECTION_CODES["CURRENCY_001"])
        else:
            status = AuditStatus.APPROVED
        
        processing_time = (time.perf_counter() - start_time) * 1000
        
        result = AuditResult(
            sku=candidate.sku,
            status=status,
            is_safe=is_safe,
            flags=flags,
            margin_violation=not margin_result["passed"],
            historical_anomaly=not historical_result["passed"],
            anomaly_score=historical_result.get("anomaly_score", 0.0),
            calculated_margin=margin_result.get("calculated_margin", 0.0),
            required_margin=margin_result.get("required_margin", 0.0),
            blocked_reason=blocked_reason,
            recommendations=[r for r in recommendations if r],
            processing_time_ms=processing_time,
        )
        
        # Log rejection si fue rechazado
        if status == AuditStatus.REJECTED and self.audit_log_repo:
            self._log_rejection(candidate, result, margin_result, historical_result, currency_result)
        
        return result

    def validate_batch(self, batch: PriceBatch) -> BatchAuditResult:
        """
        Valida un lote completo de candidatos de precio.
        """
        start_time = time.perf_counter()
        
        results: list[AuditResult] = []
        approved = 0
        rejected = 0
        pending = 0
        
        for candidate in batch.candidates:
            result = self.validate(candidate)
            results.append(result)
            
            if result.status == AuditStatus.APPROVED:
                approved += 1
            elif result.status == AuditStatus.REJECTED:
                rejected += 1
            else:
                pending += 1
        
        processing_time = (time.perf_counter() - start_time) * 1000
        
        return BatchAuditResult(
            batch_id=batch.batch_id,
            total_processed=len(results),
            approved=approved,
            rejected=rejected,
            pending_review=pending,
            results=results,
            processing_time_ms=processing_time,
        )

    def _check_margin(self, candidate: PriceCandidate) -> dict:
        """
        Verifica que el margen cumpla con el mínimo de la categoría.
        
        Regla: (Precio - Costo) / Precio >= MIN_MARGIN
        """
        if candidate.new_price <= 0:
            return {
                "passed": False,
                "reason": "Precio debe ser mayor a 0",
                "calculated_margin": 0.0,
                "required_margin": 0.0,
            }
        
        calculated_margin = float(
            (candidate.new_price - candidate.cost) / candidate.new_price
        )
        
        required_margin = float(
            CATEGORY_MARGINS.get(candidate.category, CATEGORY_MARGINS["default"])
        )
        
        passed = calculated_margin >= required_margin or candidate.is_liquidation
        
        result = {
            "passed": passed,
            "calculated_margin": calculated_margin,
            "required_margin": required_margin,
        }
        
        if not passed:
            min_price = float(candidate.cost) / (1 - required_margin)
            result["reason"] = (
                f"Margen ({calculated_margin:.1%}) inferior al mínimo "
                f"requerido ({required_margin:.0%}) para categoría '{candidate.category}'"
            )
            result["recommendation"] = (
                f"Incrementar precio a mínimo ${min_price:,.0f} para cumplir margen"
            )
        
        return result

    def _check_historical(self, candidate: PriceCandidate) -> dict:
        """
        Compara el nuevo precio vs el promedio histórico (6 meses).
        
        Algoritmo:
        1. Obtener historial de precios del SKU
        2. Calcular μ (media) y σ (desviación estándar)
        3. Calcular anomaly_score = |new_price - μ| / σ
        4. Si anomaly_score > 3 → BLOCK
        5. Si anomaly_score > 2 → REVIEW
        """
        # Si no hay repositorio de historial, aprobar por defecto
        if not self.price_history_repo:
            return {"passed": True, "anomaly_score": 0.0}
        
        try:
            stats: Optional[PriceStats] = self.price_history_repo.get_stats(
                candidate.sku,
                days=settings.HISTORICAL_DAYS
            )
            
            if not stats or stats.sample_count < 3:
                # Sin suficiente historial, aprobar con advertencia
                return {
                    "passed": True,
                    "anomaly_score": 0.0,
                    "recommendation": "SKU sin historial suficiente para análisis estadístico",
                }
            
            mean = float(stats.mean)
            std_dev = float(stats.std_dev)
            new_price = float(candidate.new_price)
            
            if std_dev == 0:
                # Sin variación histórica
                anomaly_score = 0.0 if new_price == mean else 5.0
            else:
                anomaly_score = abs(new_price - mean) / std_dev
            
            passed = anomaly_score <= self.review_threshold
            
            result = {
                "passed": passed,
                "anomaly_score": anomaly_score,
                "historical_mean": mean,
                "historical_std": std_dev,
            }
            
            if anomaly_score > self.anomaly_threshold:
                result["reason"] = REJECTION_CODES["ANOMALY_001"]
                result["recommendation"] = (
                    f"Precio ${new_price:,.0f} está {anomaly_score:.1f}σ del promedio "
                    f"histórico (${mean:,.0f}). Verificar si es correcto."
                )
            elif anomaly_score > self.review_threshold:
                result["recommendation"] = (
                    f"Precio requiere revisión manual (score: {anomaly_score:.1f}σ)"
                )
            
            return result
            
        except Exception as e:
            # En caso de error, aprobar pero registrar
            return {
                "passed": True,
                "anomaly_score": 0.0,
                "error": str(e),
            }

    def _check_currency_sanity(self, candidate: PriceCandidate) -> dict:
        """
        Detecta errores de orden de magnitud.
        
        Ejemplos de error:
        - Refrigerador a $990 CLP (falta un cero → debería ser $990.000)
        - TV 55" a $50 CLP (confusión USD/CLP)
        """
        limits = MAGNITUDE_LIMITS.get(
            candidate.category,
            MAGNITUDE_LIMITS["default"]
        )
        
        new_price = float(candidate.new_price)
        min_limit = limits["min"]
        max_limit = limits["max"]
        
        if new_price < min_limit:
            return {
                "passed": False,
                "reason": REJECTION_CODES["CURRENCY_002"],
                "recommendation": (
                    f"Precio ${new_price:,.0f} muy bajo para categoría "
                    f"'{candidate.category}' (mínimo esperado: ${min_limit:,.0f}). "
                    "¿Falta un cero?"
                ),
            }
        
        if new_price > max_limit:
            return {
                "passed": False,
                "reason": REJECTION_CODES["CURRENCY_003"],
                "recommendation": (
                    f"Precio ${new_price:,.0f} muy alto para categoría "
                    f"'{candidate.category}' (máximo esperado: ${max_limit:,.0f}). "
                    "¿Hay un cero de más?"
                ),
            }
        
        return {"passed": True}

    def _log_rejection(
        self,
        candidate: PriceCandidate,
        result: AuditResult,
        margin_result: dict,
        historical_result: dict,
        currency_result: dict,
    ) -> None:
        """Registra un rechazo en el audit log."""
        if not self.audit_log_repo:
            return
        
        log = RejectionLog(
            user_id=candidate.user_id,
            sku=candidate.sku,
            attempted_price=candidate.new_price,
            current_price=Decimal("0"),  # TODO: Obtener precio actual
            cost=candidate.cost,
            reason_for_rejection=result.blocked_reason or "Unknown",
            rejection_code=self._get_rejection_code(result),
            validation_results={
                "margin_check": margin_result,
                "historical_check": historical_result,
                "currency_check": currency_result,
            },
        )
        
        self.audit_log_repo.save(log)

    def _get_rejection_code(self, result: AuditResult) -> str:
        """Determina el código de rechazo basado en los flags."""
        if ValidationFlag.MARGIN_VIOLATION in result.flags:
            return "MARGIN_001"
        if ValidationFlag.HISTORICAL_ANOMALY in result.flags:
            return "ANOMALY_001"
        if ValidationFlag.MAGNITUDE_ERROR in result.flags:
            return "CURRENCY_001"
        return "UNKNOWN"
