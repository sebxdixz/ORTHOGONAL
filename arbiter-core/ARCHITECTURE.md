# ARBITER — Arquitectura Técnica

> **Agente de Integridad de Precios para Retail**
> Firma: ORTHOGONAL | Versión: 1.0.0

---

## VISIÓN GENERAL

ARBITER es un sistema de auditoría de precios en 3 etapas que elimina el error humano y sistémico en la fijación de precios (Over/Under pricing). Construido con **LangGraph + Pandas + Pydantic**.

```
┌─────────────────────────────────────────────────────────────────────────┐
│                           ARBITER PIPELINE                               │
├─────────────────┬─────────────────────────┬─────────────────────────────┤
│   INGEST GUARD  │  CONSISTENCY MONITOR    │   PROMO CHAOS MONKEY        │
│  (Pre-Process)  │    (Steady State)       │   (Checkout Simulation)     │
├─────────────────┼─────────────────────────┼─────────────────────────────┤
│  CSV/JSON Input │    CRON cada 10 min     │   100 combinaciones/batch   │
│  → Validación   │    → ERP vs Web vs POS  │   → Stress test promos      │
│  → Bloqueo      │    → Alertas críticas   │   → Kill Switch             │
└─────────────────┴─────────────────────────┴─────────────────────────────┘
```

---

## MÓDULO 1: INGEST GUARD (Pre-Processing)

### Propósito
Interceptar y validar cambios de precio **antes** de que lleguen al sistema de producción.

### Input
- Archivos CSV/JSON con candidatos de precio
- Formato esperado: `sku`, `new_price`, `currency`, `category`, `user_id`

### Pipeline de Validaciones

```python
class IngestGuard:
    """
    Nodo LangGraph que ejecuta validaciones secuenciales.
    Si cualquier check falla → precio BLOQUEADO.
    """
    
    def validate(self, candidate: PriceCandidate) -> AuditResult:
        checks = [
            self.historical_check,      # vs promedio 6 meses
            self.margin_protection,     # margen mínimo
            self.currency_sanity,       # orden de magnitud
        ]
        return self.run_pipeline(checks, candidate)
```

#### 1.1 Historical Check
```
Algoritmo:
1. Obtener historial de precios del SKU (últimos 6 meses)
2. Calcular μ (media) y σ (desviación estándar)
3. Si |new_price - μ| > 3σ → FLAG como anomalía
4. Calcular anomaly_score = |new_price - μ| / σ
```

**Thresholds:**
| Nivel | Desviación | Acción |
|-------|------------|--------|
| `SAFE` | < 2σ | Aprobar automáticamente |
| `REVIEW` | 2σ - 3σ | Requiere aprobación manual |
| `BLOCK` | > 3σ | Bloqueo automático |

#### 1.2 Margin Protection
```python
def margin_protection(self, candidate: PriceCandidate) -> bool:
    """
    Regla: (Precio - Costo) / Precio >= MIN_MARGIN
    
    MIN_MARGIN por categoría:
    - Electrónica: 8%
    - Alimentos: 15%
    - Vestuario: 35%
    - Default: 10%
    """
    margin = (candidate.new_price - candidate.cost) / candidate.new_price
    min_margin = CATEGORY_MARGINS.get(candidate.category, 0.10)
    
    return margin >= min_margin
```

#### 1.3 Currency Sanity Check
```python
def currency_sanity(self, candidate: PriceCandidate) -> bool:
    """
    Detecta errores de orden de magnitud.
    
    Ejemplos de error:
    - Refrigerador a $990 CLP (falta un cero → debería ser $990.000)
    - TV 55" a $50 CLP (confusión USD/CLP)
    
    Algoritmo:
    1. Obtener precio_promedio_categoria
    2. Si new_price < precio_promedio * 0.01 → ERROR CRÍTICO
    3. Si new_price > precio_promedio * 100 → ERROR CRÍTICO
    """
    avg_category_price = self.get_category_average(candidate.category)
    ratio = candidate.new_price / avg_category_price
    
    return 0.01 <= ratio <= 100
```

### Output
```python
AuditResult(
    sku="SKU123",
    is_safe=False,
    margin_violation=True,
    anomaly_score=4.2,
    blocked_reason="Margin below 8% threshold (calculated: 3.2%)",
    timestamp="2026-01-19T16:54:00Z",
    user_id="jperez"
)
```

---

## MÓDULO 2: CONSISTENCY MONITOR (Steady State)

### Propósito
Detectar discrepancias entre los precios en diferentes canales en **tiempo real**.

### Arquitectura

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│     ERP     │     │   E-COMMERCE │     │     POS     │
│  (Fuente)   │     │    (Web)     │     │  (Tienda)   │
└──────┬──────┘     └──────┬───────┘     └──────┬──────┘
       │                   │                    │
       ▼                   ▼                    ▼
┌─────────────────────────────────────────────────────┐
│              CONSISTENCY MONITOR                     │
│  ┌─────────────────────────────────────────────┐    │
│  │  CRON Job (cada 10 minutos)                 │    │
│  │  1. fetch_erp_price(sku)                    │    │
│  │  2. scrape_web_price(sku)                   │    │
│  │  3. fetch_pos_price(sku)                    │    │
│  │  4. compare_all()                           │    │
│  └─────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────┘
                         │
                         ▼
              ┌─────────────────────┐
              │  ALERT DISPATCHER   │
              │  - Slack            │
              │  - Email            │
              │  - Teams            │
              └─────────────────────┘
```

### Herramientas (LangGraph Tools)

```python
@tool
def fetch_erp_price(sku: str) -> PriceRecord:
    """
    Consulta el precio en el sistema ERP (SAP/Oracle/Custom).
    Conexión vía API REST o consulta directa a DB.
    """
    pass

@tool
def scrape_web_price(sku: str) -> PriceRecord:
    """
    Extrae el precio visible en el e-commerce propio.
    Usa Playwright headless para renderizar JS.
    Incluye manejo de:
    - Precios con descuento
    - Precios por volumen
    - Precios de oferta flash
    """
    pass

@tool  
def fetch_pos_price(sku: str) -> PriceRecord:
    """
    Consulta el precio en el sistema POS de tiendas físicas.
    Considera diferencias por sucursal.
    """
    pass
```

### Lógica de Comparación

```python
class ConsistencyMonitor:
    TOLERANCE = 0.001  # 0.1% de tolerancia por redondeo
    
    def check_consistency(self, sku: str) -> ConsistencyReport:
        erp = self.fetch_erp_price(sku)
        web = self.scrape_web_price(sku)
        pos = self.fetch_pos_price(sku)
        
        discrepancies = []
        
        # REGLA CRÍTICA: Web tiene prioridad de corrección
        if abs(web.price - erp.price) / erp.price > self.TOLERANCE:
            discrepancies.append(PriceLeak(
                type="WEB_ERP_MISMATCH",
                severity="CRITICAL",
                erp_price=erp.price,
                web_price=web.price,
                delta=web.price - erp.price
            ))
        
        if abs(pos.price - erp.price) / erp.price > self.TOLERANCE:
            discrepancies.append(PriceLeak(
                type="POS_ERP_MISMATCH", 
                severity="HIGH",
                erp_price=erp.price,
                pos_price=pos.price
            ))
        
        return ConsistencyReport(sku=sku, discrepancies=discrepancies)
```

### Alertas

| Tipo | Severidad | Canal | SLA |
|------|-----------|-------|-----|
| `WEB_ERP_MISMATCH` | CRITICAL | Slack + Email + SMS | 5 min |
| `POS_ERP_MISMATCH` | HIGH | Slack + Email | 30 min |
| `PROMO_EXPIRED` | MEDIUM | Email | 2 hrs |

---

## MÓDULO 3: PROMO CHAOS MONKEY (Checkout Simulation)

### Propósito
**Romper el sistema antes que el cliente lo haga.** Simula combinaciones extremas de descuentos para detectar precios negativos o bajo costo.

### Arquitectura

```
┌────────────────────────────────────────────────────────────────┐
│                    PROMO CHAOS MONKEY                          │
├────────────────────────────────────────────────────────────────┤
│                                                                │
│  INPUTS:                                                       │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐         │
│  │ Promociones  │  │ Cupones      │  │ BINs Banco   │         │
│  │ Activas      │  │ Disponibles  │  │ (Descuentos) │         │
│  └──────────────┘  └──────────────┘  └──────────────┘         │
│         │                │                 │                   │
│         └────────────────┼─────────────────┘                   │
│                          ▼                                     │
│  ┌─────────────────────────────────────────────────────────┐  │
│  │              COMBINATION ENGINE                          │  │
│  │  Genera 100 carritos aleatorios con:                     │  │
│  │  - 1-10 productos random                                 │  │
│  │  - 0-3 cupones aplicados                                 │  │
│  │  - 0-1 BIN bancario                                      │  │
│  │  - Descuentos por volumen                                │  │
│  └─────────────────────────────────────────────────────────┘  │
│                          │                                     │
│                          ▼                                     │
│  ┌─────────────────────────────────────────────────────────┐  │
│  │              PRICE CALCULATOR                            │  │
│  │  Para cada combinación:                                  │  │
│  │  1. Aplicar descuentos en orden de prioridad            │  │
│  │  2. Calcular precio_final por item                      │  │
│  │  3. Verificar: precio_final >= costo                    │  │
│  └─────────────────────────────────────────────────────────┘  │
│                          │                                     │
│                          ▼                                     │
│  ┌─────────────────────────────────────────────────────────┐  │
│  │              KILL SWITCH                                 │  │
│  │  Si precio_final < costo:                               │  │
│  │  → Desactivar promoción problemática                    │  │
│  │  → Notificar equipo comercial                           │  │
│  │  → Log en audit trail                                   │  │
│  └─────────────────────────────────────────────────────────┘  │
│                                                                │
└────────────────────────────────────────────────────────────────┘
```

### Modelo de Reglas de Promoción

```python
class PromoRule(BaseModel):
    rule_id: str
    name: str
    type: Literal["PERCENTAGE", "FIXED", "BOGO", "VOLUME"]
    value: float
    conditions: PromoConditions
    stackable: bool = False  # ¿Se puede combinar con otras promos?
    priority: int = 0        # Mayor = se aplica primero
    
class PromoConditions(BaseModel):
    min_cart_value: Optional[float] = None
    min_quantity: Optional[int] = None
    valid_categories: Optional[List[str]] = None
    valid_skus: Optional[List[str]] = None
    valid_bins: Optional[List[str]] = None  # BINs de tarjetas
    start_date: datetime
    end_date: datetime
```

### Simulación

```python
class ChaosMonkey:
    N_SIMULATIONS = 100
    
    def run_chaos_test(self, active_promos: List[PromoRule]) -> ChaosReport:
        violations = []
        
        for i in range(self.N_SIMULATIONS):
            cart = self.generate_random_cart()
            applicable_promos = self.get_applicable_promos(cart, active_promos)
            
            # Aplicar TODAS las promos stackeables (worst case)
            final_prices = self.calculate_final_prices(cart, applicable_promos)
            
            for item in final_prices:
                if item.final_price < item.cost:
                    violations.append(MarginViolation(
                        simulation_id=i,
                        sku=item.sku,
                        original_price=item.original_price,
                        final_price=item.final_price,
                        cost=item.cost,
                        loss=item.cost - item.final_price,
                        promos_applied=[p.rule_id for p in applicable_promos]
                    ))
        
        return ChaosReport(
            total_simulations=self.N_SIMULATIONS,
            violations=violations,
            kill_switch_triggered=len(violations) > 0
        )
```

---

## REGLAS DE NEGOCIO (HARD CONSTRAINTS)

### 1. Never Lose Money
```python
HARD_RULE_1 = """
Ningún precio puede ser aprobado si el margen es negativo.
EXCEPCIÓN: Flag explícito de 'Liquidación' con aprobación de Gerencia.
"""

def validate_margin(price: float, cost: float, is_liquidation: bool) -> bool:
    if is_liquidation:
        return True  # Permitido con flag
    return price > cost
```

### 2. Consistency (Web Priority)
```python
HARD_RULE_2 = """
El precio mostrado al cliente (Web) tiene PRIORIDAD de corrección inmediata.
Si Web != ERP → Corregir Web en < 5 minutos.
"""
```

### 3. Trazabilidad
```python
HARD_RULE_3 = """
Todo cambio de precio RECHAZADO debe guardar un log inmutable.
"""

class RejectionLog(BaseModel):
    log_id: str = Field(default_factory=lambda: str(uuid4()))
    user_id: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    sku: str
    attempted_price: float
    current_price: float
    reason_for_rejection: str
    validation_results: Dict[str, Any]
```

---

## ESTRUCTURA DE CARPETAS

```
arbiter-core/
│
├── core/                          # Núcleo del sistema
│   ├── __init__.py
│   ├── config.py                  # Configuración y constantes
│   ├── schemas.py                 # Modelos Pydantic
│   └── graph.py                   # Definición del grafo LangGraph
│
├── auditors/                      # Módulos de auditoría
│   ├── __init__.py
│   ├── ingest_guard.py           # Módulo 1
│   ├── consistency_monitor.py    # Módulo 2
│   └── chaos_monkey.py           # Módulo 3
│
├── tools/                         # Herramientas LangGraph
│   ├── __init__.py
│   ├── erp_connector.py          # Conexión a ERP
│   ├── web_scraper.py            # Scraper de e-commerce
│   ├── pos_connector.py          # Conexión a POS
│   └── notifier.py               # Sistema de alertas
│
├── simulation/                    # Motor de simulación
│   ├── __init__.py
│   ├── cart_generator.py         # Generador de carritos
│   ├── promo_engine.py           # Motor de promociones
│   └── price_calculator.py       # Calculadora de precios
│
├── storage/                       # Persistencia
│   ├── __init__.py
│   ├── price_history.py          # Historial de precios
│   └── audit_log.py              # Log de auditoría
│
├── tests/                         # Tests
│   ├── __init__.py
│   ├── test_ingest.py
│   ├── test_consistency.py
│   └── test_chaos.py
│
├── main.py                        # Entry point
├── requirements.txt               # Dependencias
└── README.md                      # Documentación
```

---

## TECNOLOGÍAS

| Componente | Tecnología | Justificación |
|------------|------------|---------------|
| Orquestación | LangGraph | Control de flujo con estados y herramientas |
| Validación | Pydantic v2 | Modelos estrictos con validación automática |
| Datos | Pandas | Análisis estadístico del historial |
| Scraping | Playwright | Renderizado JS headless robusto |
| Scheduling | APScheduler | CRON jobs en Python |
| Notificaciones | httpx | Webhooks a Slack/Teams |
| Storage | SQLite/PostgreSQL | Logs de auditoría |
| Estadística | scikit-learn | Detección de outliers (IsolationForest) |

---

## DIAGRAMAS DE FLUJO

### Flujo Principal ARBITER

```
                    ┌─────────────────┐
                    │  PRICE CHANGE   │
                    │    REQUEST      │
                    └────────┬────────┘
                             │
                             ▼
                    ┌─────────────────┐
                    │  INGEST GUARD   │
                    │  (Pre-Check)    │
                    └────────┬────────┘
                             │
              ┌──────────────┼──────────────┐
              │              │              │
              ▼              ▼              ▼
        ┌──────────┐  ┌──────────┐  ┌──────────┐
        │Historical│  │  Margin  │  │ Currency │
        │  Check   │  │Protection│  │  Sanity  │
        └────┬─────┘  └────┬─────┘  └────┬─────┘
              │              │              │
              └──────────────┼──────────────┘
                             │
                      ┌──────┴──────┐
                      │             │
                      ▼             ▼
               ┌──────────┐  ┌──────────┐
               │ APPROVED │  │ REJECTED │
               │ → Apply  │  │ → Log    │
               └──────────┘  └──────────┘
```

---

*Documento generado: 2026-01-19*
*Versión: 1.0.0*
*Autor: ORTHOGONAL Systems*
