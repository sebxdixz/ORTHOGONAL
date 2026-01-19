"""
ARBITER Core Module
Configuración, esquemas y definición del grafo LangGraph.
"""

from .config import settings, CATEGORY_MARGINS
from .schemas import (
    PriceCandidate,
    PriceBatch,
    AuditResult,
    AuditStatus,
    ValidationFlag,
    CartSimulation,
    CartItem,
    MarginViolation,
    ChaosReport,
    PromoRule,
    PromoType,
    PromoConditions,
    PriceLeak,
    ConsistencyReport,
    AlertPayload,
    RejectionLog,
    PriceHistory,
    PriceStats,
)

__all__ = [
    "settings",
    "CATEGORY_MARGINS",
    "PriceCandidate",
    "PriceBatch",
    "AuditResult",
    "AuditStatus",
    "ValidationFlag",
    "CartSimulation",
    "CartItem",
    "MarginViolation",
    "ChaosReport",
    "PromoRule",
    "PromoType",
    "PromoConditions",
    "PriceLeak",
    "ConsistencyReport",
    "AlertPayload",
    "RejectionLog",
    "PriceHistory",
    "PriceStats",
]
