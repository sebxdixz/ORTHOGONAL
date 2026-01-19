# ARBITER

> **Agente de Integridad de Precios para Retail**  
> Firma: ORTHOGONAL | Versión: 1.0.0

ARBITER es un sistema de auditoría de precios en 3 etapas que elimina el error humano y sistémico en la fijación de precios (Over/Under pricing).

---

## 🎯 Objetivo

Erradicar el error humano en la fijación de precios mediante:

1. **Ingest Guard**: Validación pre-procesamiento de cambios de precio
2. **Consistency Monitor**: Monitoreo de consistencia entre canales (ERP, Web, POS)
3. **Chaos Monkey**: Simulación de checkout para detectar márgenes negativos

---

## 🚀 Quick Start

### Instalación

```bash
# Clonar repositorio
cd arbiter-core

# Crear entorno virtual
python -m venv venv
.\venv\Scripts\activate  # Windows
# source venv/bin/activate  # Linux/Mac

# Instalar dependencias
pip install -r requirements.txt

# Instalar Playwright (para web scraping)
playwright install chromium

# Configurar variables de entorno
cp .env.example .env
# Editar .env con tus valores

# Inicializar base de datos
python main.py init-db
```

### Uso Básico

```bash
# Auditar archivo de precios
python main.py ingest --file prices.csv --output results.json

# Verificar consistencia de un SKU
python main.py monitor --sku SKU-12345

# Ejecutar Chaos Monkey
python main.py chaos --simulations 100
```

---

## 📁 Estructura del Proyecto

```
arbiter-core/
├── core/                   # Núcleo del sistema
│   ├── config.py          # Configuración y constantes
│   ├── schemas.py         # Modelos Pydantic
│   └── graph.py           # Definición del grafo LangGraph
│
├── auditors/              # Módulos de auditoría
│   ├── ingest_guard.py    # Módulo 1: Pre-procesamiento
│   ├── consistency_monitor.py  # Módulo 2: Consistencia
│   └── chaos_monkey.py    # Módulo 3: Simulación
│
├── tools/                 # Herramientas LangGraph
│   ├── erp_connector.py   # Conexión a ERP
│   ├── web_scraper.py     # Scraper de e-commerce
│   ├── pos_connector.py   # Conexión a POS
│   └── notifier.py        # Sistema de alertas
│
├── simulation/            # Motor de simulación
│   ├── cart_generator.py  # Generador de carritos
│   ├── promo_engine.py    # Motor de promociones
│   └── price_calculator.py  # Calculadora de precios
│
├── storage/               # Persistencia
│   ├── database.py        # Configuración DB
│   ├── price_history.py   # Historial de precios
│   └── audit_log.py       # Log de auditoría
│
├── tests/                 # Tests
├── main.py               # Entry point
├── requirements.txt      # Dependencias
└── .env.example          # Variables de entorno
```

---

## 🔧 Módulos

### Módulo 1: Ingest Guard

Intercepta y valida cambios de precio **antes** de que lleguen a producción.

**Validaciones:**
- **Historical Check**: Compara precio vs promedio de últimos 6 meses (detección de anomalías 3σ)
- **Margin Protection**: Verifica margen mínimo por categoría
- **Currency Sanity**: Detecta errores de orden de magnitud

```python
from auditors.ingest_guard import IngestGuard
from core.schemas import PriceCandidate

guard = IngestGuard()

candidate = PriceCandidate(
    sku="TV-SAMSUNG-55",
    new_price=599990,
    cost=450000,
    category="electronica",
    user_id="jperez"
)

result = guard.validate(candidate)
print(f"Safe: {result.is_safe}, Status: {result.status}")
```

### Módulo 2: Consistency Monitor

Detecta discrepancias entre precios en diferentes canales.

```python
from auditors.consistency_monitor import ConsistencyMonitor

monitor = ConsistencyMonitor()

# Verificar un SKU
report = await monitor.check_sku("SKU-12345")

if report.has_critical:
    print("¡ALERTA! Discrepancia crítica detectada")
```

### Módulo 3: Chaos Monkey

Simula combinaciones extremas de descuentos para detectar precios negativos.

```python
from auditors.chaos_monkey import ChaosMonkey

monkey = ChaosMonkey()

report = monkey.run_chaos_test(n_simulations=100)

if report.kill_switch_triggered:
    print(f"Kill switch activado: {report.promos_disabled}")
```

---

## ⚖️ Reglas de Negocio (Hard Constraints)

1. **Never Lose Money**: Ningún precio puede ser aprobado si el margen es negativo (excepto liquidación)

2. **Consistency**: El precio Web tiene prioridad de corrección inmediata (<5 min)

3. **Trazabilidad**: Todo cambio rechazado se guarda con: User, Timestamp, Attempted_Price, Reason

---

## 📊 Márgenes por Categoría

| Categoría | Margen Mínimo |
|-----------|---------------|
| Electrónica | 8% |
| Alimentos | 15% |
| Vestuario | 35% |
| Hogar | 20% |
| Deportes | 25% |
| Belleza | 40% |
| Default | 10% |

---

## 🔔 Notificaciones

ARBITER soporta alertas por múltiples canales:

- **Slack**: Webhook integration
- **Microsoft Teams**: Adaptive Cards
- **Email**: SMTP

Configurar en `.env`:
```
SLACK_WEBHOOK_URL=https://hooks.slack.com/services/XXX
TEAMS_WEBHOOK_URL=https://outlook.office.com/webhook/XXX
```

---

## 🧪 Testing

```bash
# Ejecutar todos los tests
pytest tests/ -v

# Con cobertura
pytest tests/ --cov=. --cov-report=html

# Solo tests de un módulo
pytest tests/test_ingest.py -v
```

---

## 📈 Roadmap

- [ ] Dashboard web para visualización
- [ ] Integración con LangSmith para trazabilidad
- [ ] API REST con FastAPI
- [ ] Modelo ML para predicción de anomalías
- [ ] Soporte multi-tenant

---

## 📄 Licencia

Propietario - ORTHOGONAL Systems © 2026

---

*Documentación generada: 2026-01-19*
