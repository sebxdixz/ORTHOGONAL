# ARCHITECTURE: Model Serving Layer

> **Objetivo:** Maximizar rentabilidad (>80% margen) mediante selección óptima de modelos LLM por tarea.

---

## 1. Model Cascading Strategy

La plataforma ORTHOGONAL opera dos agentes inteligentes. Cada tarea tiene un modelo óptimo asignado:

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                        MODEL ROUTING DECISION TREE                          │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌─────────────┐                                                            │
│  │   PROCTOR   │                                                            │
│  │  (Doc AI)   │                                                            │
│  └──────┬──────┘                                                            │
│         │                                                                   │
│         ├─── Vision/OCR ──────────▶ Claude 3.5 Sonnet (Anthropic)           │
│         │    (leer PDF/Img)           $0.003/$0.015 per 1K tokens           │
│         │                             ⚡ 2500ms latency                      │
│         │                                                                   │
│         └─── Extraction ──────────▶ GPT-4o-mini (OpenAI)                    │
│              (JSON mapping)           $0.00015/$0.0006 per 1K tokens        │
│                                       ⚡ 600ms latency                       │
│                                                                             │
│  ┌─────────────┐                                                            │
│  │   ARBITER   │                                                            │
│  │  (Pricing)  │                                                            │
│  └──────┬──────┘                                                            │
│         │                                                                   │
│         ├─── Math/Rules ──────────▶ Python Native (NO LLM!)                 │
│         │    (cálculos)               $0.00 - Deterministic                 │
│         │                             ⚡ 10ms latency                        │
│         │                                                                   │
│         └─── Fuzzy Match ─────────▶ LLaMA 3 70B via Groq                    │
│              (semántico)              $0.00059/$0.00079 per 1K tokens       │
│                                       ⚡ 300ms latency (FAST!)               │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 2. Model Registry

| Model ID | Provider | Cost (Input/Output) | Latency | Vision | JSON Mode |
|----------|----------|---------------------|---------|--------|-----------|
| `claude-3-5-sonnet` | Anthropic | $0.003 / $0.015 | 2500ms | ✅ | ✅ |
| `claude-3-haiku` | Anthropic | $0.00025 / $0.00125 | 800ms | ✅ | ✅ |
| `gpt-4o` | OpenAI | $0.005 / $0.015 | 2000ms | ✅ | ✅ |
| `gpt-4o-mini` | OpenAI | $0.00015 / $0.0006 | 600ms | ✅ | ✅ |
| `llama3-70b-groq` | Groq | $0.00059 / $0.00079 | 300ms | ❌ | ✅ |
| `llama3-8b-groq` | Groq | $0.00005 / $0.00008 | 150ms | ❌ | ✅ |
| `python-native` | Local | $0.00 | 10ms | ❌ | ❌ |

---

## 3. Routing Rules (Hard-Coded)

```python
ROUTING_RULES = {
    # PROCTOR
    (AgentType.PROCTOR, TaskComplexity.VISION): "claude-3-5-sonnet",
    (AgentType.PROCTOR, TaskComplexity.HIGH): "gpt-4o-mini",
    (AgentType.PROCTOR, TaskComplexity.LOW): "gpt-4o-mini",
    
    # ARBITER
    (AgentType.ARBITER, TaskComplexity.DETERMINISTIC): "python-native",
    (AgentType.ARBITER, TaskComplexity.FUZZY): "llama3-70b-groq",
    (AgentType.ARBITER, TaskComplexity.LOW): "llama3-8b-groq",
    (AgentType.ARBITER, TaskComplexity.HIGH): "gpt-4o-mini",
}
```

### Fallback Chain

Si un proveedor no está disponible:

```
claude-3-5-sonnet → gpt-4o → claude-3-haiku
gpt-4o-mini → llama3-70b-groq → claude-3-haiku
llama3-70b-groq → gpt-4o-mini → llama3-8b-groq
```

---

## 4. Cost Analysis per Transaction

### Escenario: Procesar 1 Factura (PROCTOR)

| Paso | Modelo | Tokens (est.) | Costo |
|------|--------|---------------|-------|
| 1. OCR/Vision | Claude Sonnet | 2000 in + 500 out | $0.0135 |
| 2. Extraction | GPT-4o-mini | 1000 in + 200 out | $0.00027 |
| **Total** | | | **$0.0138** |

### Escenario: Validar Precios (ARBITER)

| Paso | Modelo | Tokens (est.) | Costo |
|------|--------|---------------|-------|
| 1. Math Validation | Python | N/A | $0.00 |
| 2. Fuzzy Match (if needed) | Groq LLaMA | 500 in + 100 out | $0.00037 |
| **Total** | | | **$0.00037** |

### Margen Objetivo

- **Precio al cliente:** $0.10 por factura procesada
- **Costo real:** ~$0.015
- **Margen:** **85%** ✅

---

## 5. Semantic Cache

### Propósito

Evitar llamadas LLM repetidas para comparaciones semánticas idénticas.

```
"¿Es 'TV Samsung 50' lo mismo que 'Samsung LED TV 50in'?"
```

Si ya preguntamos esto antes, usamos el cache.

### Esquema PostgreSQL

```sql
CREATE TABLE semantic_cache (
    id UUID PRIMARY KEY,
    query_hash VARCHAR(64) UNIQUE,  -- SHA-256 de la consulta normalizada
    query_normalized TEXT,
    response TEXT,
    confidence DECIMAL(3,2),
    model_used VARCHAR(100),
    tokens_saved INT,
    hit_count INT DEFAULT 0,
    created_at TIMESTAMPTZ,
    expires_at TIMESTAMPTZ,
    last_hit_at TIMESTAMPTZ
);
```

### Normalización de Queries

Para comparaciones A vs B, normalizamos así:

```python
def normalize(item_a, item_b):
    # Orden alfabético para que "A vs B" == "B vs A"
    items = sorted([item_a.lower(), item_b.lower()])
    return f"{items[0]}||{items[1]}"
```

### TTL

- Default: 30 días
- High-confidence matches: 90 días
- Low-confidence: 7 días

---

## 6. Componentes Implementados

### 6.1 `app/core/llm_factory.py`

```python
class ModelRouter:
    """Intelligent model router for cost-optimized inference."""
    
    def get_client(
        agent: AgentType,
        task: TaskComplexity,
    ) -> BaseLLMClient:
        """Get optimal LLM client for agent+task."""
        
    def is_native_task(agent, task) -> bool:
        """Check if task should use Python (no LLM)."""
```

**Clientes disponibles:**
- `AnthropicClient` - Claude models
- `OpenAIClient` - GPT models
- `GroqClient` - LLaMA via Groq
- `NativeClient` - Marker for Python-only tasks

### 6.2 `app/core/semantic_cache.py`

```python
class SemanticCache:
    """PostgreSQL-backed cache for LLM responses."""
    
    async def get(item_a, item_b, context) -> CacheEntry | None
    async def set(item_a, item_b, response, ...) -> CacheEntry
    async def get_or_compute(item_a, item_b, compute_fn) -> tuple
```

### 6.3 `app/services/arbiter/math_engine.py`

```python
class ArbiterMathEngine:
    """🚫 NO LLM - Pure Python calculations."""
    
    def calculate_margin(cost, price) -> Decimal
    def validate_line_item(po_qty, po_price, inv_qty, inv_price) -> list[Discrepancy]
    def validate_invoice_vs_po(invoice_data, po_data) -> ValidationResult
```

### 6.4 `app/services/arbiter/fuzzy_matcher.py`

```python
class FuzzyMatcher:
    """Semantic matching via Groq LLaMA."""
    
    async def match(item_a, item_b, context) -> MatchResult
    async def batch_match(pairs) -> list[MatchResult]
```

### 6.5 `src/tools/vision_ocr.py`

```python
class VisionOCRProcessor:
    """Claude Sonnet-powered document extraction."""
    
    async def extract_from_pdf(pdf_path) -> InvoiceModel
    async def extract_from_image(image_bytes) -> InvoiceModel
```

### 6.6 `src/tools/extraction_llm.py`

```python
class ExtractionLLM:
    """GPT-4o-mini powered JSON structuring."""
    
    async def extract_to_schema(raw_text, schema) -> dict
    async def normalize_vendor_name(raw_name) -> str
    async def classify_discrepancy(data) -> dict
```

---

## 7. Configuración de API Keys

```env
# .env
ANTHROPIC_API_KEY=sk-ant-...
OPENAI_API_KEY=sk-...
GROQ_API_KEY=gsk_...
```

---

## 8. Uso

```python
from app.core.llm_factory import get_router, AgentType, TaskComplexity

# Obtener cliente para OCR (Claude Sonnet)
router = get_router()
vision_client = router.get_client(AgentType.PROCTOR, TaskComplexity.VISION)

# Procesar documento
result = await vision_client.complete(
    prompt="Extract invoice data...",
    images=[pdf_bytes],
    json_mode=True,
)

# Para cálculos matemáticos - NO USAR LLM
if router.is_native_task(AgentType.ARBITER, TaskComplexity.DETERMINISTIC):
    from app.services.arbiter import ArbiterMathEngine
    engine = ArbiterMathEngine()
    validation = engine.validate_invoice_vs_po(invoice, po)
```

---

## 9. Métricas de Monitoreo

| Métrica | Target | Alerta |
|---------|--------|--------|
| Costo por factura | < $0.02 | > $0.05 |
| Latencia OCR | < 3000ms | > 5000ms |
| Latencia Extraction | < 1000ms | > 2000ms |
| Cache hit rate | > 40% | < 20% |
| Margen por transacción | > 80% | < 70% |

---

## 10. Diagrama de Flujo Completo

```
                    ┌──────────────┐
                    │   Documento  │
                    │  (PDF/Image) │
                    └──────┬───────┘
                           │
                           ▼
            ┌──────────────────────────────┐
            │      VisionOCRProcessor      │
            │     (Claude 3.5 Sonnet)      │
            │   $0.003-0.015/1K tokens     │
            └──────────────┬───────────────┘
                           │
                           ▼
            ┌──────────────────────────────┐
            │       ExtractionLLM          │
            │       (GPT-4o-mini)          │
            │  $0.00015-0.0006/1K tokens   │
            └──────────────┬───────────────┘
                           │
           ┌───────────────┴───────────────┐
           │                               │
           ▼                               ▼
┌──────────────────────┐       ┌──────────────────────┐
│  ArbiterMathEngine   │       │    FuzzyMatcher      │
│   (Python Native)    │       │  (Groq LLaMA 70B)    │
│        $0.00         │       │ $0.0006-0.0008/1K    │
└──────────────────────┘       └──────────────────────┘
           │                               │
           └───────────────┬───────────────┘
                           │
                           ▼
            ┌──────────────────────────────┐
            │       ValidationResult       │
            │    + Cost Tracking + Logs    │
            └──────────────────────────────┘
```

---

**Última actualización:** Enero 2026  
**Versión:** 2.0.0  
**Autor:** ORTHOGONAL Engineering
