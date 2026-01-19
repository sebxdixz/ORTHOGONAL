"""
ARBITER Data Schemas
Modelos Pydantic v2 para validación y serialización.
"""

from pydantic import BaseModel, Field, field_validator, model_validator
from typing import Optional, Literal, Any
from datetime import datetime
from decimal import Decimal
from enum import Enum
from uuid import uuid4


# ============================================================
# ENUMS
# ============================================================

class AuditStatus(str, Enum):
    """Estado de una auditoría de precio."""
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    PENDING_REVIEW = "PENDING_REVIEW"


class ValidationFlag(str, Enum):
    """Flags de validación activados."""
    HISTORICAL_ANOMALY = "HISTORICAL_ANOMALY"
    MARGIN_VIOLATION = "MARGIN_VIOLATION"
    CURRENCY_ERROR = "CURRENCY_ERROR"
    MAGNITUDE_ERROR = "MAGNITUDE_ERROR"


class PromoType(str, Enum):
    """Tipos de promoción soportados."""
    PERCENTAGE = "PERCENTAGE"
    FIXED_AMOUNT = "FIXED_AMOUNT"
    BOGO = "BOGO"
    VOLUME = "VOLUME"
    BIN_DISCOUNT = "BIN_DISCOUNT"


class LeakSeverity(str, Enum):
    """Severidad de discrepancias de precio."""
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class AlertChannel(str, Enum):
    """Canales de notificación disponibles."""
    SLACK = "SLACK"
    EMAIL = "EMAIL"
    TEAMS = "TEAMS"
    SMS = "SMS"
    WEBHOOK = "WEBHOOK"


# ============================================================
# MODELOS DE ENTRADA
# ============================================================

class PriceCandidate(BaseModel):
    """
    Representa un candidato de cambio de precio que debe ser auditado.
    """
    sku: str = Field(
        ..., 
        min_length=3, 
        max_length=50,
        description="Código único del producto"
    )
    new_price: Decimal = Field(
        ..., 
        gt=0,
        description="Nuevo precio propuesto (debe ser > 0)"
    )
    currency: Literal["CLP", "USD", "EUR"] = Field(
        default="CLP",
        description="Moneda del precio"
    )
    cost: Decimal = Field(
        ..., 
        ge=0,
        description="Costo del producto"
    )
    category: str = Field(
        ...,
        description="Categoría del producto"
    )
    user_id: str = Field(
        ...,
        description="ID del usuario que propone el cambio"
    )
    is_liquidation: bool = Field(
        default=False,
        description="Flag de liquidación (permite margen negativo)"
    )
    effective_date: Optional[datetime] = Field(
        default=None,
        description="Fecha de entrada en vigencia"
    )
    notes: Optional[str] = Field(
        default=None,
        max_length=500,
        description="Notas adicionales"
    )

    @field_validator('sku')
    @classmethod
    def sku_uppercase(cls, v: str) -> str:
        return v.upper().strip()

    @field_validator('category')
    @classmethod
    def category_lowercase(cls, v: str) -> str:
        return v.lower().strip()

    @model_validator(mode='after')
    def check_liquidation_margin(self):
        if not self.is_liquidation and self.new_price <= self.cost:
            raise ValueError(
                f"Precio ({self.new_price}) debe ser mayor al costo ({self.cost}). "
                "Use is_liquidation=True para permitir margen negativo."
            )
        return self


class PriceBatch(BaseModel):
    """Lote de candidatos de precio para procesamiento batch."""
    batch_id: str = Field(default_factory=lambda: str(uuid4()))
    candidates: list[PriceCandidate] = Field(..., min_length=1, max_length=10000)
    submitted_by: str
    submitted_at: datetime = Field(default_factory=datetime.utcnow)
    source: Literal["CSV", "JSON", "API", "ERP"] = Field(default="API")

    @property
    def total_items(self) -> int:
        return len(self.candidates)


# ============================================================
# MODELOS DE AUDITORÍA
# ============================================================

class AuditResult(BaseModel):
    """Resultado de la auditoría de un candidato de precio."""
    audit_id: str = Field(default_factory=lambda: str(uuid4()))
    sku: str
    
    status: AuditStatus
    is_safe: bool
    
    flags: list[ValidationFlag] = Field(default_factory=list)
    margin_violation: bool = Field(default=False)
    historical_anomaly: bool = Field(default=False)
    
    anomaly_score: float = Field(default=0.0, ge=0.0)
    calculated_margin: float = Field(default=0.0)
    required_margin: float = Field(default=0.0)
    
    blocked_reason: Optional[str] = None
    recommendations: list[str] = Field(default_factory=list)
    
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    processing_time_ms: float = Field(default=0.0)
    auditor_version: str = Field(default="1.0.0")


class BatchAuditResult(BaseModel):
    """Resultado consolidado de la auditoría de un lote."""
    batch_id: str
    total_processed: int
    approved: int
    rejected: int
    pending_review: int
    results: list[AuditResult]
    processing_time_ms: float
    timestamp: datetime = Field(default_factory=datetime.utcnow)

    @property
    def approval_rate(self) -> float:
        return self.approved / self.total_processed if self.total_processed > 0 else 0.0


# ============================================================
# MODELOS DE SIMULACIÓN
# ============================================================

class CartItem(BaseModel):
    """Producto en un carrito de compra simulado."""
    sku: str
    name: str
    quantity: int = Field(..., ge=1, le=100)
    unit_price: Decimal = Field(..., gt=0)
    cost: Decimal = Field(..., ge=0)
    category: str

    @property
    def subtotal(self) -> Decimal:
        return self.unit_price * self.quantity

    @property
    def total_cost(self) -> Decimal:
        return self.cost * self.quantity


class CartSimulation(BaseModel):
    """Carrito de compra simulado para pruebas de promociones."""
    simulation_id: str = Field(default_factory=lambda: str(uuid4()))
    items: list[CartItem] = Field(..., min_length=1, max_length=50)
    
    applied_coupons: list[str] = Field(default_factory=list)
    applied_promos: list[str] = Field(default_factory=list)
    bank_bin: Optional[str] = None
    
    subtotal: Decimal = Field(default=Decimal("0"))
    total_discounts: Decimal = Field(default=Decimal("0"))
    final_price: Decimal = Field(default=Decimal("0"))
    total_cost: Decimal = Field(default=Decimal("0"))
    
    is_profitable: bool = Field(default=True)
    margin: Decimal = Field(default=Decimal("0"))

    @model_validator(mode='after')
    def calculate_totals(self):
        self.subtotal = sum(item.subtotal for item in self.items)
        self.total_cost = sum(item.total_cost for item in self.items)
        
        if self.final_price == 0:
            self.final_price = self.subtotal - self.total_discounts
        
        self.is_profitable = self.final_price >= self.total_cost
        
        if self.final_price > 0:
            self.margin = (self.final_price - self.total_cost) / self.final_price
        
        return self


class MarginViolation(BaseModel):
    """Registro de una violación de margen encontrada en simulación."""
    violation_id: str = Field(default_factory=lambda: str(uuid4()))
    simulation_id: str
    sku: str
    
    original_price: Decimal
    final_price: Decimal
    cost: Decimal
    loss_per_unit: Decimal
    
    promos_applied: list[str]
    severity: Literal["WARNING", "CRITICAL"] = Field(default="CRITICAL")


class ChaosReport(BaseModel):
    """Reporte consolidado de las pruebas de Chaos Monkey."""
    report_id: str = Field(default_factory=lambda: str(uuid4()))
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    
    total_simulations: int
    products_tested: int
    promos_tested: int
    
    violations_found: int
    violations: list[MarginViolation] = Field(default_factory=list)
    
    kill_switch_triggered: bool = Field(default=False)
    promos_disabled: list[str] = Field(default_factory=list)
    
    max_loss_detected: Decimal = Field(default=Decimal("0"))
    avg_margin_tested: Decimal = Field(default=Decimal("0"))

    @property
    def success_rate(self) -> float:
        if self.total_simulations == 0:
            return 0.0
        return (self.total_simulations - self.violations_found) / self.total_simulations


# ============================================================
# MODELOS DE PROMOCIONES
# ============================================================

class PromoConditions(BaseModel):
    """Condiciones para aplicar una promoción."""
    min_cart_value: Optional[Decimal] = None
    min_quantity: Optional[int] = None
    max_quantity: Optional[int] = None
    valid_categories: Optional[list[str]] = None
    valid_skus: Optional[list[str]] = None
    excluded_skus: Optional[list[str]] = None
    valid_bins: Optional[list[str]] = None
    valid_days: Optional[list[int]] = None
    start_date: datetime
    end_date: datetime
    max_uses_total: Optional[int] = None
    max_uses_per_user: Optional[int] = None


class PromoRule(BaseModel):
    """Definición completa de una regla de promoción."""
    rule_id: str
    name: str
    description: Optional[str] = None
    type: PromoType
    value: Decimal
    
    conditions: PromoConditions
    
    stackable: bool = Field(default=False)
    priority: int = Field(default=0)
    applies_to: Literal["ITEM", "CART", "SHIPPING"] = Field(default="ITEM")
    
    is_active: bool = Field(default=True)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    created_by: str

    def is_valid_now(self) -> bool:
        now = datetime.utcnow()
        return (
            self.is_active and
            self.conditions.start_date <= now <= self.conditions.end_date
        )


# ============================================================
# MODELOS DE ALERTAS
# ============================================================

class PriceLeak(BaseModel):
    """Discrepancia de precio entre canales."""
    leak_id: str = Field(default_factory=lambda: str(uuid4()))
    sku: str
    
    type: Literal[
        "WEB_ERP_MISMATCH",
        "POS_ERP_MISMATCH",
        "WEB_POS_MISMATCH",
        "PROMO_EXPIRED",
        "PRICE_LOWER_THAN_COST"
    ]
    severity: LeakSeverity
    
    erp_price: Optional[Decimal] = None
    web_price: Optional[Decimal] = None
    pos_price: Optional[Decimal] = None
    
    delta: Decimal
    delta_percentage: float
    
    detected_at: datetime = Field(default_factory=datetime.utcnow)
    resolved_at: Optional[datetime] = None
    resolution_notes: Optional[str] = None


class ConsistencyReport(BaseModel):
    """Reporte de consistencia para un SKU o lote."""
    report_id: str = Field(default_factory=lambda: str(uuid4()))
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    
    skus_checked: int
    discrepancies_found: int
    discrepancies: list[PriceLeak] = Field(default_factory=list)
    
    critical_count: int = Field(default=0)
    high_count: int = Field(default=0)

    @property
    def has_critical(self) -> bool:
        return self.critical_count > 0


class AlertPayload(BaseModel):
    """Payload estructurado para enviar alertas."""
    alert_id: str = Field(default_factory=lambda: str(uuid4()))
    
    title: str
    message: str
    severity: LeakSeverity
    
    source: Literal["INGEST_GUARD", "CONSISTENCY_MONITOR", "CHAOS_MONKEY"]
    channels: list[AlertChannel]
    
    metadata: dict = Field(default_factory=dict)
    
    created_at: datetime = Field(default_factory=datetime.utcnow)
    sent_at: Optional[datetime] = None
    acknowledged_at: Optional[datetime] = None
    acknowledged_by: Optional[str] = None


# ============================================================
# MODELOS DE PERSISTENCIA
# ============================================================

class RejectionLog(BaseModel):
    """Log inmutable de un cambio de precio rechazado."""
    log_id: str = Field(default_factory=lambda: str(uuid4()))
    
    user_id: str
    user_name: Optional[str] = None
    user_email: Optional[str] = None
    
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    
    sku: str
    attempted_price: Decimal
    current_price: Decimal
    cost: Decimal
    
    reason_for_rejection: str
    rejection_code: str
    
    validation_results: dict[str, Any] = Field(default_factory=dict)
    
    source_file: Optional[str] = None
    batch_id: Optional[str] = None
    ip_address: Optional[str] = None

    class Config:
        frozen = True


class PriceHistory(BaseModel):
    """Registro histórico de precios."""
    sku: str
    price: Decimal
    cost: Decimal
    recorded_at: datetime
    source: Literal["ERP", "WEB", "POS", "MANUAL"]


class PriceStats(BaseModel):
    """Estadísticas calculadas del historial de precios."""
    sku: str
    period_days: int
    
    mean: Decimal
    std_dev: Decimal
    min_price: Decimal
    max_price: Decimal
    median: Decimal
    
    sample_count: int
    last_updated: datetime
