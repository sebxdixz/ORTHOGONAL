# PROCTOR — Arquitectura Técnica

> Documento de especificación para el agente autónomo de conciliación de importaciones.

---

## 1. STATE SCHEMA (`ProctorState`)

El estado del agente es inmutable entre transiciones y contiene toda la información necesaria para el procesamiento.

### 1.1 Definición TypedDict

```python
from typing import TypedDict, List, Dict, Optional, Literal
from pydantic import BaseModel

class ProctorState(TypedDict):
    # === INPUT DATA ===
    invoice_data: Optional[Dict]           # Datos extraídos del PDF/Invoice
    purchase_order_data: Optional[Dict]    # Datos traídos del ERP (OC)
    
    # === PROCESSING RESULTS ===
    discrepancies: List[DiscrepancyModel]  # Lista de discrepancias detectadas
    confidence_score: float                 # Score de confianza del análisis (0-1)
    
    # === CONTROL FLAGS ===
    human_approval_required: bool          # Flag para human-in-the-loop
    current_status: Literal[
        "pending",
        "processing", 
        "awaiting_approval",
        "approved",
        "rejected",
        "info_requested",
        "error"
    ]
    
    # === METADATA ===
    trace_id: str                          # UUID para trazabilidad
    timestamps: Dict[str, str]             # Registro de tiempos por nodo
    error_context: Optional[Dict]          # Contexto de error si aplica
    
    # === OUTPUT ===
    final_action: Optional[Literal[
        "auto_approved",
        "human_approved", 
        "claim_sent",
        "info_request_sent"
    ]]
    notification_sent: bool
```

### 1.2 Modelos Pydantic Asociados

#### InvoiceModel

```python
from pydantic import BaseModel, Field, field_validator
from datetime import date
from decimal import Decimal

class InvoiceLineItem(BaseModel):
    sku: str = Field(..., min_length=1, max_length=50)
    description: str
    quantity: int = Field(..., gt=0)
    unit_price: Decimal = Field(..., ge=0, decimal_places=2)
    total: Decimal = Field(..., ge=0)
    
    @field_validator('total')
    @classmethod
    def validate_total(cls, v, info):
        expected = info.data['quantity'] * info.data['unit_price']
        if abs(v - expected) > Decimal('0.01'):
            raise ValueError(f'Total mismatch: {v} != {expected}')
        return v

class InvoiceModel(BaseModel):
    model_config = {"strict": True}
    
    invoice_number: str = Field(..., pattern=r'^INV-\d{6,10}$')
    vendor_id: str
    vendor_name: str
    issue_date: date
    due_date: date
    currency: str = Field(..., pattern=r'^[A-Z]{3}$')
    line_items: List[InvoiceLineItem] = Field(..., min_length=1)
    subtotal: Decimal
    tax: Decimal = Field(..., ge=0)
    total: Decimal
    
    @property
    def computed_total(self) -> Decimal:
        return sum(item.total for item in self.line_items) + self.tax
```

#### PurchaseOrderModel

```python
class PurchaseOrderLineItem(BaseModel):
    sku: str
    description: str
    quantity_ordered: int = Field(..., gt=0)
    quantity_received: int = Field(..., ge=0)
    unit_price: Decimal
    
class PurchaseOrderModel(BaseModel):
    model_config = {"strict": True}
    
    po_number: str = Field(..., pattern=r'^PO-\d{6,10}$')
    vendor_id: str
    created_date: date
    expected_delivery: date
    status: Literal["open", "partial", "complete", "cancelled"]
    line_items: List[PurchaseOrderLineItem]
    total_amount: Decimal
```

#### DiscrepancyModel

```python
class DiscrepancyModel(BaseModel):
    discrepancy_id: str = Field(default_factory=lambda: str(uuid4()))
    type: Literal[
        "quantity_mismatch",
        "price_mismatch", 
        "sku_not_found",
        "total_mismatch",
        "date_anomaly",
        "vendor_mismatch"
    ]
    severity: Literal["low", "medium", "high", "critical"]
    field: str                              # Campo afectado
    expected_value: str
    actual_value: str
    difference: Optional[Decimal] = None    # Diferencia numérica si aplica
    difference_percentage: Optional[float] = None
    requires_human_review: bool = False
    notes: Optional[str] = None
```

---

## 2. GRAPH TOPOLOGY

### 2.1 Diagrama de Nodos

```
                    ┌─────────────────┐
                    │   START/INPUT   │
                    └────────┬────────┘
                             │
                             ▼
                    ┌─────────────────┐
                    │   IngestNode    │
                    │  (Parse Input)  │
                    └────────┬────────┘
                             │
                    ┌────────┴────────┐
                    │ Validation OK?  │
                    └────────┬────────┘
                      Yes    │    No
                    ┌────────┴────────┐
                    ▼                 ▼
           ┌─────────────┐    ┌──────────────┐
           │   OCRNode   │    │  ErrorState  │
           │  (Extract)  │    │ (Info Req.)  │
           └──────┬──────┘    └──────────────┘
                  │
                  ▼
         ┌─────────────────┐
         │  ReasoningNode  │
         │ (Compare & Detect)
         └────────┬────────┘
                  │
         ┌────────┴────────┐
         │  Discrepancies? │
         └────────┬────────┘
           None   │   Found
         ┌────────┴────────┐
         ▼                 ▼
  ┌────────────┐   ┌─────────────────┐
  │ AutoApprove│   │  ActionNode     │
  │  (< limit) │   │ (Human Review)  │◄── interrupt_before
  └─────┬──────┘   └────────┬────────┘
        │                   │
        └─────────┬─────────┘
                  │
                  ▼
         ┌─────────────────┐
         │ NotificationNode│
         │ (Send Report)   │
         └────────┬────────┘
                  │
                  ▼
              ┌───────┐
              │  END  │
              └───────┘
```

### 2.2 Definición de Nodos

#### IngestNode
```python
"""
Responsabilidad: Recibir y validar inputs iniciales.
Input: Raw data (email attachment, PDF path, API payload)
Output: ProctorState con invoice_data poblado o error_context
Transición: OCRNode | ErrorState
"""
```

#### OCRNode
```python
"""
Responsabilidad: Extraer texto estructurado de documentos.
Input: ProctorState con documento raw
Output: ProctorState con invoice_data estructurado (InvoiceModel)
Herramientas: Azure Document Intelligence / Tesseract / LLM Vision
Transición: ReasoningNode
"""
```

#### ReasoningNode
```python
"""
Responsabilidad: Comparar Invoice vs Purchase Order, detectar outliers.
Input: ProctorState con invoice_data y purchase_order_data
Output: ProctorState con discrepancies poblado
Lógica:
  - Comparar SKUs y cantidades
  - Detectar diferencias de precio > threshold
  - Calcular confidence_score
  - Determinar human_approval_required
Transición: ActionNode | AutoApprove
"""
```

#### ActionNode
```python
"""
Responsabilidad: Ejecutar acciones basadas en el análisis.
Input: ProctorState con discrepancies y flags de control
Output: ProctorState con final_action definido
Acciones posibles:
  - Aprobar automáticamente (si < threshold)
  - Solicitar aprobación humana (interrupt)
  - Generar reclamo al proveedor
  - Solicitar información adicional
HUMAN-IN-THE-LOOP: interrupt_before=["ActionNode"]
Transición: NotificationNode
"""
```

#### NotificationNode
```python
"""
Responsabilidad: Enviar notificaciones y reportes.
Input: ProctorState completo
Output: ProctorState con notification_sent=True
Canales:
  - Email al equipo de compras
  - Slack notification
  - Log en sistema de auditoría
Transición: END
"""
```

---

## 3. CONDITIONAL EDGES

```python
def route_after_reasoning(state: ProctorState) -> str:
    """Determina el siguiente nodo después del razonamiento."""
    
    discrepancies = state.get("discrepancies", [])
    
    # Sin discrepancias → auto-aprobar
    if not discrepancies:
        return "auto_approve"
    
    # Discrepancias críticas → siempre revisión humana
    critical = any(d.severity == "critical" for d in discrepancies)
    if critical:
        return "action_node"
    
    # Verificar threshold de auto-aprobación
    total_diff = sum(d.difference or 0 for d in discrepancies)
    if total_diff <= settings.AUTO_APPROVE_LIMIT:
        return "auto_approve"
    
    return "action_node"


def route_after_ingest(state: ProctorState) -> str:
    """Determina si continuar o ir a estado de error."""
    
    if state.get("error_context"):
        return "error_state"
    
    if not state.get("invoice_data"):
        return "info_request"
    
    return "ocr_node"
```

---

## 4. HUMAN-IN-THE-LOOP PATTERN

### 4.1 Configuración del Interrupt

```python
from langgraph.graph import StateGraph
from langgraph.checkpoint.memory import MemorySaver

# Crear grafo
graph_builder = StateGraph(ProctorState)

# Agregar nodos...
graph_builder.add_node("action_node", action_node)

# Compilar con interrupt
checkpointer = MemorySaver()
graph = graph_builder.compile(
    checkpointer=checkpointer,
    interrupt_before=["action_node"]  # ← HUMAN-IN-THE-LOOP
)
```

### 4.2 Flujo de Aprobación

```python
# 1. Ejecutar hasta el interrupt
thread_config = {"configurable": {"thread_id": trace_id}}
result = graph.invoke(initial_state, thread_config)

# 2. El grafo se pausa antes de ActionNode
if result["human_approval_required"]:
    # Mostrar discrepancias al usuario
    display_discrepancies(result["discrepancies"])
    
    # Esperar input humano
    human_decision = await get_human_approval()  # "approve" | "reject" | "modify"
    
    # 3. Continuar con la decisión
    updated_state = {**result, "human_decision": human_decision}
    final_result = graph.invoke(updated_state, thread_config)
```

---

## 5. LOGGING & TRAZABILIDAD

### 5.1 Estructura del Log

```python
import structlog

logger = structlog.get_logger()

# Cada transición de nodo genera un log
logger.info(
    "node_transition",
    trace_id=state["trace_id"],
    from_node="reasoning_node",
    to_node="action_node",
    timestamp=datetime.utcnow().isoformat(),
    state_snapshot={
        "discrepancies_count": len(state["discrepancies"]),
        "human_approval_required": state["human_approval_required"],
        "confidence_score": state["confidence_score"]
    }
)
```

### 5.2 Timestamp Tracking

```python
def update_timestamp(state: ProctorState, node_name: str) -> ProctorState:
    """Actualiza el timestamp para el nodo actual."""
    timestamps = state.get("timestamps", {})
    timestamps[node_name] = datetime.utcnow().isoformat()
    return {**state, "timestamps": timestamps}
```

---

## 6. ERROR HANDLING

### 6.1 Estados de Error

```python
class ProctorError(Exception):
    """Base exception para errores del agente."""
    pass

class ValidationError(ProctorError):
    """Datos de entrada inválidos."""
    pass

class ERPConnectionError(ProctorError):
    """No se pudo conectar al ERP."""
    pass

class OCRExtractionError(ProctorError):
    """Fallo en la extracción de texto."""
    pass

class InsufficientDataError(ProctorError):
    """Datos insuficientes para procesar."""
    pass
```

### 6.2 Transición a Estado de Información

```python
def handle_missing_data(state: ProctorState, missing_fields: List[str]) -> ProctorState:
    """Transiciona a estado de solicitud de información."""
    return {
        **state,
        "current_status": "info_requested",
        "error_context": {
            "type": "missing_data",
            "missing_fields": missing_fields,
            "timestamp": datetime.utcnow().isoformat()
        },
        "final_action": "info_request_sent"
    }
```

---

## 7. MÉTRICAS Y OBSERVABILIDAD

| Métrica | Descripción | Tipo |
|---------|-------------|------|
| `proctor.invoices.processed` | Facturas procesadas | Counter |
| `proctor.discrepancies.detected` | Discrepancias encontradas | Counter |
| `proctor.processing.duration_ms` | Tiempo de procesamiento | Histogram |
| `proctor.human_approvals.requested` | Aprobaciones humanas solicitadas | Counter |
| `proctor.auto_approvals.count` | Aprobaciones automáticas | Counter |
| `proctor.errors.count` | Errores por tipo | Counter |

---

## 8. SECURITY CONSIDERATIONS

- **API Keys:** Nunca en código, siempre en `.env` o secrets manager
- **PII:** Datos de facturas logueados sin información sensible
- **Audit Trail:** Cada acción queda registrada con usuario y timestamp
- **Rate Limiting:** Límites en llamadas a LLM y servicios externos
