# ORTHOGONAL_PROCTOR_CORE

> **Agente Autónomo de Logística y Conciliación de Importaciones**

Core del sistema PROCTOR — Motor de procesamiento cognitivo para automatización de cadenas de suministro.

---

## Stack Tecnológico

| Tecnología | Versión | Propósito |
|------------|---------|-----------|
| Python | 3.11+ | Runtime principal |
| LangGraph | 0.2.x | Orquestación de agentes (StateGraph) |
| Pydantic | 2.x | Validación estricta de schemas |
| OpenAI SDK | 1.x | LLM para razonamiento |
| Anthropic SDK | 0.34.x | LLM alternativo (Claude) |
| Supabase | - | Base de datos + Pgvector |
| Pytest | 8.x | Testing unitario |
| Structlog | 24.x | Logging estructurado |

---

## Arquitectura de Alto Nivel

```
┌─────────────────────────────────────────────────────────────────┐
│                        PROCTOR AGENT                            │
├─────────────────────────────────────────────────────────────────┤
│  ┌─────────┐   ┌─────────┐   ┌───────────┐   ┌──────────────┐  │
│  │ INGEST  │──▶│   OCR   │──▶│ REASONING │──▶│    ACTION    │  │
│  │  NODE   │   │  NODE   │   │   NODE    │   │     NODE     │  │
│  └─────────┘   └─────────┘   └───────────┘   └──────┬───────┘  │
│                                                      │          │
│                              ┌───────────────────────┘          │
│                              ▼                                  │
│                      ┌──────────────┐                           │
│                      │ NOTIFICATION │                           │
│                      │     NODE     │                           │
│                      └──────────────┘                           │
├─────────────────────────────────────────────────────────────────┤
│  [HUMAN-IN-THE-LOOP]  interrupt_before=["ActionNode"]          │
└─────────────────────────────────────────────────────────────────┘
```

---

## Setup del Entorno

### Opción 1: UV (Recomendado)

```bash
# Instalar uv si no está instalado
pip install uv

# Crear entorno virtual
uv venv

# Activar entorno (Windows PowerShell)
.venv\Scripts\Activate.ps1

# Instalar dependencias
uv pip install -r requirements.txt
```

### Opción 2: Poetry

```bash
# Instalar poetry si no está instalado
pip install poetry

# Instalar dependencias
poetry install

# Activar shell
poetry shell
```

---

## Variables de Entorno

Crear archivo `.env` en la raíz:

```env
# LLM Providers
OPENAI_API_KEY=sk-...
ANTHROPIC_API_KEY=sk-ant-...

# Supabase
SUPABASE_URL=https://xxx.supabase.co
SUPABASE_KEY=eyJ...

# Configuración del Agente
PROCTOR_LOG_LEVEL=INFO
PROCTOR_ENV=development
PROCTOR_HUMAN_APPROVAL_ENABLED=true

# Thresholds
PROCTOR_DISCREPANCY_THRESHOLD=0.05
PROCTOR_AUTO_APPROVE_LIMIT=1000.00
```

---

## Estructura del Proyecto

```
proctor-core/
│
├── src/
│   ├── __init__.py
│   ├── main.py                    # Entry point
│   │
│   ├── agent/
│   │   ├── __init__.py
│   │   ├── graph.py               # LangGraph StateGraph
│   │   ├── state.py               # ProctorState definition
│   │   └── nodes/
│   │       ├── __init__.py
│   │       ├── ingest.py          # IngestNode
│   │       ├── ocr.py             # OCRNode
│   │       ├── reasoning.py       # ReasoningNode
│   │       ├── action.py          # ActionNode
│   │       └── notification.py    # NotificationNode
│   │
│   ├── models/
│   │   ├── __init__.py
│   │   ├── invoice.py             # InvoiceModel (Pydantic)
│   │   ├── purchase_order.py      # PurchaseOrderModel
│   │   └── discrepancy.py         # DiscrepancyModel
│   │
│   ├── tools/
│   │   ├── __init__.py
│   │   ├── erp_client.py          # Mock ERP integration
│   │   ├── email_client.py        # Mock email sender
│   │   └── ocr_processor.py       # OCR extraction
│   │
│   ├── core/
│   │   ├── __init__.py
│   │   ├── config.py              # Settings (Pydantic Settings)
│   │   ├── logging.py             # Structlog configuration
│   │   └── exceptions.py          # Custom exceptions
│   │
│   └── utils/
│       ├── __init__.py
│       └── validators.py          # Custom validators
│
├── tests/
│   ├── __init__.py
│   ├── conftest.py                # Pytest fixtures
│   ├── test_models.py
│   ├── test_reasoning.py
│   └── test_graph.py
│
├── data/
│   └── samples/                   # Sample invoices/OCs for testing
│
├── .env.example
├── .gitignore
├── pyproject.toml
├── requirements.txt
└── README.md
```

---

## Ejecución

### Simulación de Consola

```bash
python -m src.main
```

### Ejecutar Tests

```bash
pytest tests/ -v
```

### Ejecutar con Logging Verbose

```bash
PROCTOR_LOG_LEVEL=DEBUG python -m src.main
```

---

## Axiomas del Sistema

| # | Axioma | Implementación |
|---|--------|----------------|
| 1 | **Validación Estricta** | Nada entra al grafo sin pasar por Pydantic |
| 2 | **Trazabilidad Total** | Cada transición logueada con timestamp |
| 3 | **Resiliencia** | Datos faltantes → Estado "Solicitud de Información" |
| 4 | **Human-in-the-Loop** | Aprobación humana antes de acciones críticas |

---

## Licencia

Propietario © ORTHOGONAL 2026. Todos los derechos reservados.
