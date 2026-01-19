# ARBITER — Data Schemas (Pydantic Models)

> Modelos de datos estrictos para validación y serialización.
> Todos los modelos usan **Pydantic v2** con validación automática.

---

## ÍNDICE

1. [Modelos de Entrada](#1-modelos-de-entrada)
2. [Modelos de Auditoría](#2-modelos-de-auditoría)
3. [Modelos de Simulación](#3-modelos-de-simulación)
4. [Modelos de Promociones](#4-modelos-de-promociones)
5. [Modelos de Alertas](#5-modelos-de-alertas)
6. [Modelos de Persistencia](#6-modelos-de-persistencia)

---

## 1. MODELOS DE ENTRADA

### PriceCandidate

Modelo estricto para la subida/modificación de precios.

```python
from pydantic import BaseModel, Field, field_validator, model_validator
from typing import Optional, Literal
from datetime import datetime
from decimal import Decimal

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
        description="Categoría del producto (ej: 'electronica', 'alimentos')"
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
        description="Fecha de entrada en vigencia (None = inmediato)"
    )
    notes: Optional[str] = Field(
        default=None,
        max_length=500,
        description="Notas adicionales del usuario"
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
        """Si no es liquidación, el precio debe ser mayor al costo."""
        if not self.is_liquidation and self.new_price <= self.cost:
            raise ValueError(
                f"Precio ({self.new_price}) debe ser mayor al costo ({self.cost}). "
                "Use is_liquidation=True para permitir margen negativo."
            )
        return self

    class Config:
        json_schema_extra = {
            "example": {
                "sku": "TV-SAMSUNG-55",
                "new_price": 599990,
                "currency": "CLP",
                "cost": 450000,
                "category": "electronica",
                "user_id": "jperez",
                "is_liquidation": False
            }
        }
```

### PriceBatch

Para subidas masivas de precios.

```python
class PriceBatch(BaseModel):
    """
    Lote de candidatos de precio para procesamiento batch.
    """
    batch_id: str = Field(
        default_factory=lambda: str(uuid4()),
        description="ID único del lote"
    )
    candidates: list[PriceCandidate] = Field(
        ...,
        min_length=1,
        max_length=10000,
        description="Lista de candidatos de precio"
    )
    submitted_by: str = Field(
        ...,
        description="Usuario que envía el lote"
    )
    submitted_at: datetime = Field(
        default_factory=datetime.utcnow
    )
    source: Literal["CSV", "JSON", "API", "ERP"] = Field(
        default="API",
        description="Origen del lote"
    )

    @property
    def total_items(self) -> int:
        return len(self.candidates)
```

---

## 2. MODELOS DE AUDITORÍA

### AuditResult

Objeto de salida principal con flags de validación.

```python
from enum import Enum

class AuditStatus(str, Enum):
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    PENDING_REVIEW = "PENDING_REVIEW"

class ValidationFlag(str, Enum):
    HISTORICAL_ANOMALY = "HISTORICAL_ANOMALY"
    MARGIN_VIOLATION = "MARGIN_VIOLATION"
    CURRENCY_ERROR = "CURRENCY_ERROR"
    MAGNITUDE_ERROR = "MAGNITUDE_ERROR"

class AuditResult(BaseModel):
    """
    Resultado de la auditoría de un candidato de precio.
    """
    audit_id: str = Field(
        default_factory=lambda: str(uuid4()),
        description="ID único de la auditoría"
    )
    sku: str = Field(..., description="SKU auditado")
    
    # Status general
    status: AuditStatus = Field(
        ...,
        description="Estado final de la auditoría"
    )
    is_safe: bool = Field(
        ...,
        description="True si el precio pasó todas las validaciones"
    )
    
    # Flags específicos
    flags: list[ValidationFlag] = Field(
        default_factory=list,
        description="Lista de flags activados"
    )
    margin_violation: bool = Field(
        default=False,
        description="True si el margen es insuficiente"
    )
    historical_anomaly: bool = Field(
        default=False,
        description="True si el precio es anómalo vs histórico"
    )
    
    # Métricas
    anomaly_score: float = Field(
        default=0.0,
        ge=0.0,
        description="Score de anomalía (0 = normal, >3 = crítico)"
    )
    calculated_margin: float = Field(
        default=0.0,
        description="Margen calculado como porcentaje"
    )
    required_margin: float = Field(
        default=0.0,
        description="Margen mínimo requerido para la categoría"
    )
    
    # Contexto
    blocked_reason: Optional[str] = Field(
        default=None,
        description="Razón del bloqueo (si aplica)"
    )
    recommendations: list[str] = Field(
        default_factory=list,
        description="Recomendaciones para el usuario"
    )
    
    # Metadata
    timestamp: datetime = Field(
        default_factory=datetime.utcnow
    )
    processing_time_ms: float = Field(
        default=0.0,
        description="Tiempo de procesamiento en milisegundos"
    )
    auditor_version: str = Field(
        default="1.0.0",
        description="Versión del auditor"
    )

    class Config:
        json_schema_extra = {
            "example": {
                "audit_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
                "sku": "TV-SAMSUNG-55",
                "status": "REJECTED",
                "is_safe": False,
                "flags": ["MARGIN_VIOLATION"],
                "margin_violation": True,
                "historical_anomaly": False,
                "anomaly_score": 1.2,
                "calculated_margin": 0.032,
                "required_margin": 0.08,
                "blocked_reason": "Margen (3.2%) inferior al mínimo requerido (8%) para categoría 'electronica'",
                "recommendations": [
                    "Incrementar precio a mínimo $486.000 para cumplir margen",
                    "O solicitar aprobación de Gerencia para liquidación"
                ],
                "timestamp": "2026-01-19T16:54:00Z",
                "processing_time_ms": 45.3
            }
        }
```

### BatchAuditResult

Resultado de auditoría de un lote completo.

```python
class BatchAuditResult(BaseModel):
    """
    Resultado consolidado de la auditoría de un lote.
    """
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
        if self.total_processed == 0:
            return 0.0
        return self.approved / self.total_processed

    @property
    def rejection_rate(self) -> float:
        if self.total_processed == 0:
            return 0.0
        return self.rejected / self.total_processed
```

---

## 3. MODELOS DE SIMULACIÓN

### CartItem

Item individual en un carrito de simulación.

```python
class CartItem(BaseModel):
    """
    Producto en un carrito de compra simulado.
    """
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
```

### CartSimulation

Modelo para probar combinaciones de descuentos.

```python
class CartSimulation(BaseModel):
    """
    Carrito de compra simulado para pruebas de promociones.
    """
    simulation_id: str = Field(
        default_factory=lambda: str(uuid4())
    )
    items: list[CartItem] = Field(
        ...,
        min_length=1,
        max_length=50,
        description="Items en el carrito"
    )
    
    # Descuentos aplicados
    applied_coupons: list[str] = Field(
        default_factory=list,
        description="Códigos de cupón aplicados"
    )
    applied_promos: list[str] = Field(
        default_factory=list,
        description="IDs de promociones automáticas aplicadas"
    )
    bank_bin: Optional[str] = Field(
        default=None,
        description="BIN de tarjeta bancaria (6 dígitos)"
    )
    
    # Resultados
    subtotal: Decimal = Field(
        default=Decimal("0"),
        description="Subtotal antes de descuentos"
    )
    total_discounts: Decimal = Field(
        default=Decimal("0"),
        description="Total de descuentos aplicados"
    )
    final_price: Decimal = Field(
        default=Decimal("0"),
        description="Precio final después de descuentos"
    )
    total_cost: Decimal = Field(
        default=Decimal("0"),
        description="Costo total de los productos"
    )
    
    # Validación
    is_profitable: bool = Field(
        default=True,
        description="True si final_price >= total_cost"
    )
    margin: Decimal = Field(
        default=Decimal("0"),
        description="Margen de la transacción"
    )
    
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

    class Config:
        json_schema_extra = {
            "example": {
                "simulation_id": "sim-001",
                "items": [
                    {
                        "sku": "TV-55",
                        "name": "TV Samsung 55\"",
                        "quantity": 1,
                        "unit_price": 599990,
                        "cost": 450000,
                        "category": "electronica"
                    }
                ],
                "applied_coupons": ["VERANO20"],
                "applied_promos": ["promo-blackfriday"],
                "bank_bin": "411111",
                "subtotal": 599990,
                "total_discounts": 180000,
                "final_price": 419990,
                "total_cost": 450000,
                "is_profitable": False,
                "margin": -0.071
            }
        }
```

### MarginViolation

Violación de margen detectada en simulación.

```python
class MarginViolation(BaseModel):
    """
    Registro de una violación de margen encontrada en simulación.
    """
    violation_id: str = Field(default_factory=lambda: str(uuid4()))
    simulation_id: str
    sku: str
    
    original_price: Decimal
    final_price: Decimal
    cost: Decimal
    loss_per_unit: Decimal = Field(
        ...,
        description="Pérdida por unidad (cost - final_price)"
    )
    
    promos_applied: list[str] = Field(
        ...,
        description="Lista de promociones que causaron la violación"
    )
    
    severity: Literal["WARNING", "CRITICAL"] = Field(
        default="CRITICAL"
    )
    
    @field_validator('severity', mode='before')
    @classmethod
    def calculate_severity(cls, v, info):
        # Si la pérdida es > 10% del costo, es CRITICAL
        return v
```

### ChaosReport

Reporte completo de la simulación Chaos Monkey.

```python
class ChaosReport(BaseModel):
    """
    Reporte consolidado de las pruebas de Chaos Monkey.
    """
    report_id: str = Field(default_factory=lambda: str(uuid4()))
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    
    # Configuración
    total_simulations: int
    products_tested: int
    promos_tested: int
    
    # Resultados
    violations_found: int
    violations: list[MarginViolation] = Field(default_factory=list)
    
    # Acciones
    kill_switch_triggered: bool = Field(
        default=False,
        description="True si se activó el kill switch"
    )
    promos_disabled: list[str] = Field(
        default_factory=list,
        description="Promociones desactivadas automáticamente"
    )
    
    # Métricas
    max_loss_detected: Decimal = Field(
        default=Decimal("0"),
        description="Mayor pérdida detectada en una transacción"
    )
    avg_margin_tested: Decimal = Field(
        default=Decimal("0"),
        description="Margen promedio en las simulaciones"
    )
    
    @property
    def success_rate(self) -> float:
        if self.total_simulations == 0:
            return 0.0
        return (self.total_simulations - self.violations_found) / self.total_simulations
```

---

## 4. MODELOS DE PROMOCIONES

### PromoRule

Regla de promoción para el motor de cálculo.

```python
class PromoType(str, Enum):
    PERCENTAGE = "PERCENTAGE"      # 20% off
    FIXED_AMOUNT = "FIXED_AMOUNT"  # $10.000 off
    BOGO = "BOGO"                  # Buy One Get One
    VOLUME = "VOLUME"              # 3x2, 2x1
    BIN_DISCOUNT = "BIN_DISCOUNT"  # Descuento por BIN bancario

class PromoConditions(BaseModel):
    """
    Condiciones que deben cumplirse para aplicar una promoción.
    """
    min_cart_value: Optional[Decimal] = None
    min_quantity: Optional[int] = None
    max_quantity: Optional[int] = None
    valid_categories: Optional[list[str]] = None
    valid_skus: Optional[list[str]] = None
    excluded_skus: Optional[list[str]] = None
    valid_bins: Optional[list[str]] = None
    valid_days: Optional[list[int]] = None  # 0=Lunes, 6=Domingo
    start_date: datetime
    end_date: datetime
    max_uses_total: Optional[int] = None
    max_uses_per_user: Optional[int] = None

class PromoRule(BaseModel):
    """
    Definición completa de una regla de promoción.
    """
    rule_id: str
    name: str
    description: Optional[str] = None
    type: PromoType
    value: Decimal = Field(
        ...,
        description="Valor del descuento (% o monto fijo)"
    )
    
    conditions: PromoConditions
    
    # Comportamiento
    stackable: bool = Field(
        default=False,
        description="¿Se puede combinar con otras promos?"
    )
    priority: int = Field(
        default=0,
        description="Orden de aplicación (mayor = primero)"
    )
    applies_to: Literal["ITEM", "CART", "SHIPPING"] = Field(
        default="ITEM"
    )
    
    # Estado
    is_active: bool = Field(default=True)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    created_by: str
    
    def is_valid_now(self) -> bool:
        now = datetime.utcnow()
        return (
            self.is_active and
            self.conditions.start_date <= now <= self.conditions.end_date
        )
```

---

## 5. MODELOS DE ALERTAS

### PriceLeak

Discrepancia de precio detectada.

```python
class LeakSeverity(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"

class PriceLeak(BaseModel):
    """
    Discrepancia de precio entre canales.
    """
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
    
    delta: Decimal = Field(
        ...,
        description="Diferencia de precio"
    )
    delta_percentage: float = Field(
        ...,
        description="Diferencia porcentual"
    )
    
    detected_at: datetime = Field(default_factory=datetime.utcnow)
    resolved_at: Optional[datetime] = None
    resolution_notes: Optional[str] = None

class ConsistencyReport(BaseModel):
    """
    Reporte de consistencia para un SKU o lote.
    """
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
```

### AlertPayload

Payload para notificaciones.

```python
class AlertChannel(str, Enum):
    SLACK = "SLACK"
    EMAIL = "EMAIL"
    TEAMS = "TEAMS"
    SMS = "SMS"
    WEBHOOK = "WEBHOOK"

class AlertPayload(BaseModel):
    """
    Payload estructurado para enviar alertas.
    """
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
```

---

## 6. MODELOS DE PERSISTENCIA

### RejectionLog

Log inmutable de rechazos (HARD CONSTRAINT #3).

```python
class RejectionLog(BaseModel):
    """
    Log inmutable de un cambio de precio rechazado.
    CUMPLE CON: Hard Constraint #3 - Trazabilidad
    """
    log_id: str = Field(
        default_factory=lambda: str(uuid4()),
        description="ID único e inmutable"
    )
    
    # ¿Quién?
    user_id: str
    user_name: Optional[str] = None
    user_email: Optional[str] = None
    
    # ¿Cuándo?
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    
    # ¿Qué?
    sku: str
    attempted_price: Decimal
    current_price: Decimal
    cost: Decimal
    
    # ¿Por qué?
    reason_for_rejection: str
    rejection_code: str  # Ej: "MARGIN_001", "ANOMALY_003"
    
    # Contexto completo
    validation_results: dict = Field(
        default_factory=dict,
        description="Resultados detallados de cada validación"
    )
    
    # Metadata
    source_file: Optional[str] = None
    batch_id: Optional[str] = None
    ip_address: Optional[str] = None
    
    class Config:
        frozen = True  # Inmutable después de creación
        
        json_schema_extra = {
            "example": {
                "log_id": "log-a1b2c3d4",
                "user_id": "jperez",
                "user_name": "Juan Pérez",
                "timestamp": "2026-01-19T16:54:00Z",
                "sku": "TV-SAMSUNG-55",
                "attempted_price": 450000,
                "current_price": 599990,
                "cost": 480000,
                "reason_for_rejection": "Precio por debajo del costo sin flag de liquidación",
                "rejection_code": "MARGIN_001",
                "validation_results": {
                    "historical_check": {"passed": True, "anomaly_score": 1.2},
                    "margin_check": {"passed": False, "calculated": -0.067},
                    "currency_check": {"passed": True}
                }
            }
        }
```

### PriceHistory

Registro histórico de precios para análisis estadístico.

```python
class PriceHistory(BaseModel):
    """
    Registro histórico de precios para cálculos estadísticos.
    """
    sku: str
    price: Decimal
    cost: Decimal
    recorded_at: datetime
    source: Literal["ERP", "WEB", "POS", "MANUAL"]
    
class PriceStats(BaseModel):
    """
    Estadísticas calculadas del historial de precios.
    """
    sku: str
    period_days: int
    
    mean: Decimal
    std_dev: Decimal
    min_price: Decimal
    max_price: Decimal
    median: Decimal
    
    sample_count: int
    last_updated: datetime
```

---

## USO EN CÓDIGO

```python
# Ejemplo de uso en el Ingest Guard
from arbiter.core.schemas import PriceCandidate, AuditResult, AuditStatus

def audit_price(candidate: PriceCandidate) -> AuditResult:
    # Validaciones...
    
    return AuditResult(
        sku=candidate.sku,
        status=AuditStatus.APPROVED if is_safe else AuditStatus.REJECTED,
        is_safe=is_safe,
        margin_violation=margin < MIN_MARGIN,
        anomaly_score=score,
        calculated_margin=margin,
        required_margin=MIN_MARGIN,
        blocked_reason=reason if not is_safe else None
    )
```

---

*Documento generado: 2026-01-19*
*Versión: 1.0.0*
*Pydantic Version: 2.x*
