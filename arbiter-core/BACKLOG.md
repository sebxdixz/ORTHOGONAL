# ARBITER — Backlog de Desarrollo

> Ejecutar en orden secuencial. Marcar [x] al completar.
> Prioridad: P0 (Crítico) → P1 (Alto) → P2 (Medio) → P3 (Bajo)

---

## FASE 0: DOCUMENTACIÓN TÉCNICA ✓

- [x] Crear ARCHITECTURE.md (3 módulos del agente)
- [x] Crear DATA_SCHEMAS.md (Modelos Pydantic)
- [x] Crear BACKLOG.md (Este archivo)
- [ ] Crear README.md con instrucciones de instalación

---

## FASE 1: CONFIGURACIÓN INICIAL [P0]

- [ ] **1.1** Crear estructura de carpetas
  ```
  arbiter-core/
  ├── core/
  ├── auditors/
  ├── tools/
  ├── simulation/
  ├── storage/
  └── tests/
  ```

- [ ] **1.2** Inicializar proyecto Python
  ```bash
  cd arbiter-core
  python -m venv venv
  pip install -r requirements.txt
  ```

- [ ] **1.3** Crear `requirements.txt`
  ```
  langgraph>=0.2.0
  langchain>=0.2.0
  pydantic>=2.0.0
  pandas>=2.0.0
  numpy>=1.24.0
  scikit-learn>=1.3.0
  playwright>=1.40.0
  apscheduler>=3.10.0
  httpx>=0.25.0
  python-dotenv>=1.0.0
  sqlalchemy>=2.0.0
  pytest>=7.4.0
  pytest-asyncio>=0.21.0
  ```

- [ ] **1.4** Crear `core/config.py`
  - Variables de entorno
  - Constantes de negocio (márgenes por categoría)
  - Configuración de alertas

- [ ] **1.5** Crear `.env.example`
  ```
  ERP_API_URL=
  ERP_API_KEY=
  WEB_BASE_URL=
  SLACK_WEBHOOK_URL=
  TEAMS_WEBHOOK_URL=
  DATABASE_URL=
  ```

---

## FASE 2: MODELOS PYDANTIC [P0]

- [ ] **2.1** Implementar `core/schemas.py`
  - [ ] `PriceCandidate` con validadores
  - [ ] `PriceBatch` para procesamiento masivo
  - [ ] `AuditResult` con flags
  - [ ] `AuditStatus` enum

- [ ] **2.2** Implementar modelos de simulación
  - [ ] `CartItem`
  - [ ] `CartSimulation`
  - [ ] `MarginViolation`
  - [ ] `ChaosReport`

- [ ] **2.3** Implementar modelos de promociones
  - [ ] `PromoType` enum
  - [ ] `PromoConditions`
  - [ ] `PromoRule`

- [ ] **2.4** Implementar modelos de alertas
  - [ ] `PriceLeak`
  - [ ] `ConsistencyReport`
  - [ ] `AlertPayload`

- [ ] **2.5** Implementar modelos de persistencia
  - [ ] `RejectionLog` (inmutable)
  - [ ] `PriceHistory`
  - [ ] `PriceStats`

- [ ] **2.6** Crear tests unitarios para validadores
  ```bash
  pytest tests/test_schemas.py -v
  ```

---

## FASE 3: MÓDULO INGEST GUARD [P0]

- [ ] **3.1** Crear `auditors/ingest_guard.py`
  - Clase `IngestGuard` con pipeline de validaciones

- [ ] **3.2** Implementar `historical_check()`
  - Calcular media y desviación estándar (6 meses)
  - Detectar anomalías con threshold 3σ
  - Retornar `anomaly_score`

- [ ] **3.3** Implementar `margin_protection()`
  - Tabla de márgenes por categoría:
    | Categoría | Margen Mínimo |
    |-----------|---------------|
    | electronica | 8% |
    | alimentos | 15% |
    | vestuario | 35% |
    | hogar | 20% |
    | default | 10% |

- [ ] **3.4** Implementar `currency_sanity()`
  - Detectar errores de orden de magnitud
  - Comparar vs promedio de categoría
  - Flag si `ratio < 0.01` o `ratio > 100`

- [ ] **3.5** Implementar detección de outliers con scikit-learn
  - Opción A: `IsolationForest` para detección automática
  - Opción B: Z-Score simple (Mean/StdDev)
  - Configurar en `config.py` cuál usar

- [ ] **3.6** Crear tests para Ingest Guard
  ```python
  # test_ingest.py
  def test_margin_violation_detected()
  def test_historical_anomaly_flagged()
  def test_currency_error_blocked()
  def test_valid_price_approved()
  def test_liquidation_flag_allows_negative_margin()
  ```

---

## FASE 4: STORAGE & LOGGING [P1]

- [ ] **4.1** Crear `storage/database.py`
  - Configuración SQLAlchemy
  - Modelos ORM para persistencia

- [ ] **4.2** Crear `storage/price_history.py`
  - `save_price_record()`
  - `get_price_history(sku, days=180)`
  - `calculate_stats(sku)` → `PriceStats`

- [ ] **4.3** Crear `storage/audit_log.py`
  - `log_rejection()` → inmutable
  - `get_rejections_by_user(user_id)`
  - `get_rejections_by_sku(sku)`
  - `get_rejections_by_date_range(start, end)`

- [ ] **4.4** Implementar migraciones
  ```bash
  alembic init migrations
  alembic revision --autogenerate -m "initial"
  alembic upgrade head
  ```

---

## FASE 5: HERRAMIENTAS (LangGraph Tools) [P1]

- [ ] **5.1** Crear `tools/erp_connector.py`
  - `@tool fetch_erp_price(sku: str) -> PriceRecord`
  - Manejo de autenticación
  - Retry logic con backoff exponencial
  - Cache de resultados (TTL: 5 min)

- [ ] **5.2** Crear `tools/web_scraper.py`
  - `@tool scrape_web_price(sku: str) -> PriceRecord`
  - Playwright headless
  - Manejo de precios con descuento
  - Extracción de precio regular y precio oferta
  - Detección de "Producto no disponible"

- [ ] **5.3** Crear `tools/pos_connector.py`
  - `@tool fetch_pos_price(sku: str) -> PriceRecord`
  - Soporte para múltiples sucursales
  - Agregación de precios (min/max/avg por sucursal)

- [ ] **5.4** Crear `tools/notifier.py`
  - `send_slack_alert(payload: AlertPayload)`
  - `send_email_alert(payload: AlertPayload)`
  - `send_teams_alert(payload: AlertPayload)`
  - Rate limiting para evitar spam

- [ ] **5.5** Tests de integración para tools
  ```python
  # Mocks para APIs externas
  @pytest.fixture
  def mock_erp_api():
      ...
  ```

---

## FASE 6: MÓDULO CONSISTENCY MONITOR [P1]

- [ ] **6.1** Crear `auditors/consistency_monitor.py`
  - Clase `ConsistencyMonitor`
  - Método `check_sku(sku)` → `ConsistencyReport`
  - Método `check_batch(skus: list)` → `list[ConsistencyReport]`

- [ ] **6.2** Implementar lógica de comparación
  ```python
  TOLERANCE = 0.001  # 0.1%
  
  if abs(web - erp) / erp > TOLERANCE:
      → PriceLeak(type="WEB_ERP_MISMATCH", severity="CRITICAL")
  ```

- [ ] **6.3** Configurar CRON job
  ```python
  # Usar APScheduler
  scheduler = BackgroundScheduler()
  scheduler.add_job(
      monitor.run_check,
      'interval',
      minutes=10,
      id='consistency_check'
  )
  ```

- [ ] **6.4** Implementar priorización de SKUs
  - Top 100 SKUs por ventas → check cada 10 min
  - SKUs con cambio reciente → check cada 5 min
  - Resto del catálogo → check cada hora

- [ ] **6.5** Tests para Consistency Monitor
  ```python
  def test_web_erp_mismatch_detected()
  def test_within_tolerance_no_alert()
  def test_critical_alert_sent()
  ```

---

## FASE 7: MÓDULO CHAOS MONKEY [P1]

- [ ] **7.1** Crear `simulation/cart_generator.py`
  - `generate_random_cart(n_items: int)` → `CartSimulation`
  - Configurar distribución de productos
  - Generar combinaciones realistas

- [ ] **7.2** Crear `simulation/promo_engine.py`
  - `load_active_promos()` → `list[PromoRule]`
  - `get_applicable_promos(cart, promos)` → `list[PromoRule]`
  - `apply_promos(cart, promos)` → `CartSimulation`

- [ ] **7.3** Crear `simulation/price_calculator.py`
  - `calculate_item_price(item, promos)`
  - Respetar prioridad de promos
  - Manejar promos stackables vs exclusivas

- [ ] **7.4** Crear `auditors/chaos_monkey.py`
  - `run_chaos_test(n_simulations=100)` → `ChaosReport`
  - Detectar `final_price < cost`
  - Generar `MarginViolation`

- [ ] **7.5** Implementar Kill Switch
  ```python
  def activate_kill_switch(promo_id: str):
      """
      Desactiva una promoción automáticamente.
      1. Marca como inactive en DB
      2. Notifica equipo comercial
      3. Log en audit trail
      """
  ```

- [ ] **7.6** Tests para Chaos Monkey
  ```python
  def test_negative_margin_detected()
  def test_kill_switch_triggered()
  def test_stackable_promos_combined()
  def test_100_simulations_complete()
  ```

---

## FASE 8: GRAFO LANGGRAPH [P1]

- [ ] **8.1** Crear `core/graph.py`
  - Definir nodos del grafo
  - Definir edges y condiciones
  - Compilar grafo

- [ ] **8.2** Implementar nodos
  ```python
  @node
  def ingest_node(state: ArbiterState) -> ArbiterState:
      ...
  
  @node
  def consistency_node(state: ArbiterState) -> ArbiterState:
      ...
  
  @node  
  def chaos_node(state: ArbiterState) -> ArbiterState:
      ...
  ```

- [ ] **8.3** Definir estado del grafo
  ```python
  class ArbiterState(TypedDict):
      candidates: list[PriceCandidate]
      audit_results: list[AuditResult]
      consistency_reports: list[ConsistencyReport]
      chaos_report: Optional[ChaosReport]
      alerts_sent: list[str]
  ```

- [ ] **8.4** Implementar routing condicional
  - Si hay violaciones → enviar alertas
  - Si es CRITICAL → activar kill switch
  - Si todo OK → aprobar cambios

---

## FASE 9: API & ENTRY POINTS [P2]

- [ ] **9.1** Crear `main.py`
  - Entry point principal
  - CLI con argparse o click
  - Modos: `ingest`, `monitor`, `chaos`, `full`

- [ ] **9.2** Crear API REST (opcional)
  ```python
  # FastAPI
  @app.post("/audit/price")
  async def audit_price(candidate: PriceCandidate):
      ...
  
  @app.post("/audit/batch")
  async def audit_batch(batch: PriceBatch):
      ...
  
  @app.get("/consistency/{sku}")
  async def check_consistency(sku: str):
      ...
  ```

- [ ] **9.3** Documentación de API
  - Swagger/OpenAPI automático
  - Ejemplos de uso

---

## FASE 10: NOTIFICACIONES [P2]

- [ ] **10.1** Configurar Slack integration
  - Crear Slack App
  - Webhook URL en `.env`
  - Templates de mensajes

- [ ] **10.2** Configurar Email
  - SMTP o servicio (SendGrid, SES)
  - Templates HTML para alertas

- [ ] **10.3** Configurar Microsoft Teams
  - Webhook connector
  - Adaptive Cards para mensajes ricos

- [ ] **10.4** Implementar escalamiento
  - Si no se resuelve en X minutos → escalar a siguiente nivel
  - Configurar cadena de escalamiento

---

## FASE 11: TESTING & QA [P2]

- [ ] **11.1** Tests unitarios completos
  ```bash
  pytest tests/ -v --cov=arbiter --cov-report=html
  # Target: >80% coverage
  ```

- [ ] **11.2** Tests de integración
  - Mock de APIs externas
  - Test del flujo completo

- [ ] **11.3** Tests de carga
  - Procesar 10,000 candidatos en batch
  - Medir tiempos de respuesta

- [ ] **11.4** Crear datos de prueba
  - Fixtures con casos edge
  - CSV de ejemplo con errores intencionales

---

## FASE 12: DEPLOY & MONITORING [P3]

- [ ] **12.1** Dockerizar aplicación
  ```dockerfile
  FROM python:3.11-slim
  ...
  ```

- [ ] **12.2** Configurar logging estructurado
  - JSON logs para análisis
  - Niveles: DEBUG, INFO, WARNING, ERROR

- [ ] **12.3** Métricas de observabilidad
  - Prometheus metrics
  - Dashboards en Grafana

- [ ] **12.4** Health checks
  - `/health` endpoint
  - Verificación de conexiones

---

## NOTAS TÉCNICAS

### Dependencias Críticas
| Paquete | Versión | Uso |
|---------|---------|-----|
| LangGraph | ≥0.2.0 | Orquestación del agente |
| Pydantic | ≥2.0.0 | Validación de datos |
| Pandas | ≥2.0.0 | Análisis estadístico |
| Playwright | ≥1.40.0 | Web scraping |
| scikit-learn | ≥1.3.0 | Detección de outliers |

### Riesgos Identificados
1. **Performance del scraper**: Puede ser lento con muchos SKUs → Implementar pool de workers
2. **Rate limiting de APIs**: ERP puede tener límites → Implementar queue con backoff
3. **Falsos positivos**: Detector de anomalías muy sensible → Calibrar thresholds con datos reales

### Métricas de Éxito
- Tiempo de detección de Price Leak: < 15 minutos
- Precisión del detector de anomalías: > 95%
- Uptime del monitor: 99.9%
- Cobertura de tests: > 80%

---

## PRÓXIMOS PASOS INMEDIATOS

1. ⏳ **Aprobar documentación técnica** (ARCHITECTURE, DATA_SCHEMAS, BACKLOG)
2. 📁 Crear estructura de carpetas
3. 📦 Instalar dependencias
4. 🧪 Implementar modelos Pydantic con tests
5. 🔍 Implementar Ingest Guard (módulo crítico)

---

*Última actualización: 2026-01-19*
*Versión del documento: 1.0.0*
