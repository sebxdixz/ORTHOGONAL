# PROCTOR Core — Backlog de Desarrollo

> Ejecutar en orden secuencial. Marcar [x] al completar.

---

## FASE 0: DOCUMENTACIÓN ✓

- [x] Crear README.md
- [x] Crear ARCHITECTURE.md
- [x] Crear BACKLOG.md

---

## FASE 1: SETUP DEL ENTORNO ✓

- [x] **1.1** Crear estructura de carpetas
  ```
  proctor-core/
  ├── src/
  │   ├── agent/nodes/
  │   ├── models/
  │   ├── tools/
  │   ├── core/
  │   └── utils/
  └── tests/
  ```

- [x] **1.2** Crear `pyproject.toml` con dependencias
  ```toml
  [project]
  name = "proctor-core"
  version = "0.1.0"
  requires-python = ">=3.11"
  dependencies = [
    "langgraph>=0.2.0",
    "langchain-openai>=0.2.0",
    "langchain-anthropic>=0.2.0",
    "pydantic>=2.0.0",
    "pydantic-settings>=2.0.0",
    "structlog>=24.0.0",
    "python-dotenv>=1.0.0",
    "httpx>=0.27.0",
  ]
  ```

- [x] **1.3** Crear `requirements.txt` (alternativa a pyproject)

- [x] **1.4** Crear `.env.example` con todas las variables

- [x] **1.5** Crear `.gitignore`

- [x] **1.6** Configurar `src/core/config.py` (Pydantic Settings)
  - Cargar variables de entorno
  - Validar configuración al inicio
  - Definir defaults sensatos

- [x] **1.7** Configurar `src/core/logging.py` (Structlog)
  - Formato JSON para producción
  - Formato colorizado para desarrollo
  - Incluir trace_id en todos los logs

---

## FASE 2: MODELOS PYDANTIC (Strict Schemas) ✓

- [x] **2.1** Crear `src/models/invoice.py`
  - `InvoiceLineItem` (sku, description, quantity, unit_price, total)
  - `InvoiceModel` (invoice_number, vendor_id, dates, line_items, totals)
  - Validators para consistencia de totales
  - `model_config = {"strict": True}`

- [x] **2.2** Crear `src/models/purchase_order.py`
  - `PurchaseOrderLineItem` (sku, quantity_ordered, quantity_received)
  - `PurchaseOrderModel` (po_number, vendor_id, status, line_items)
  - Validators para cantidades

- [x] **2.3** Crear `src/models/discrepancy.py`
  - `DiscrepancyModel` (type, severity, field, expected, actual, difference)
  - Enum para tipos de discrepancia
  - Enum para severidad

- [x] **2.4** Crear `src/models/__init__.py`
  - Exportar todos los modelos

- [x] **2.5** Crear `src/core/exceptions.py`
  - `ProctorError` (base)
  - `ValidationError`
  - `ERPConnectionError`
  - `OCRExtractionError`
  - `InsufficientDataError`

---

## FASE 3: MOCK TOOLS ✓

- [x] **3.1** Crear `src/tools/erp_client.py`
  - `MockERPClient` class
  - `get_purchase_order(po_number: str) -> PurchaseOrderModel`
  - `get_vendor_info(vendor_id: str) -> dict`
  - Simular latencia (async sleep)
  - Datos de prueba hardcodeados

- [x] **3.2** Crear `src/tools/email_client.py`
  - `MockEmailClient` class
  - `send_notification(to: str, subject: str, body: str) -> bool`
  - `send_claim(vendor_email: str, discrepancies: List) -> bool`
  - Log de emails enviados (sin enviar realmente)

- [x] **3.3** Crear `src/tools/ocr_processor.py`
  - `MockOCRProcessor` class
  - `extract_from_pdf(pdf_path: str) -> dict`
  - `extract_with_llm(image_bytes: bytes) -> InvoiceModel`
  - Simular extracción con datos de prueba

- [x] **3.4** Crear `src/tools/__init__.py`
  - Exportar todos los tools

---

## FASE 4: AGENT STATE & GRAPH ✓

- [x] **4.1** Crear `src/agent/state.py`
  - `ProctorState(TypedDict)` completo
  - Helper functions para manipular estado
  - `create_initial_state()` factory

- [x] **4.2** Crear `src/agent/nodes/ingest.py`
  - `ingest_node(state: ProctorState) -> ProctorState`
  - Validar input con Pydantic
  - Registrar timestamp
  - Manejar errores gracefully

- [x] **4.3** Crear `src/agent/nodes/ocr.py`
  - `ocr_node(state: ProctorState) -> ProctorState`
  - Llamar a OCRProcessor
  - Convertir output a InvoiceModel
  - Manejar fallos de extracción

- [x] **4.4** Crear `src/agent/nodes/reasoning.py`
  - `reasoning_node(state: ProctorState) -> ProctorState`
  - Comparar invoice vs purchase_order
  - Detectar discrepancias:
    - Cantidad diferente
    - Precio diferente (> threshold)
    - SKU no encontrado
    - Total no coincide
  - Calcular confidence_score
  - Determinar human_approval_required

- [x] **4.5** Crear `src/agent/nodes/action.py`
  - `action_node(state: ProctorState) -> ProctorState`
  - Decidir acción basada en discrepancias
  - Auto-aprobar si < threshold
  - Preparar claim si necesario
  - Respetar human_decision si existe

- [x] **4.6** Crear `src/agent/nodes/notification.py`
  - `notification_node(state: ProctorState) -> ProctorState`
  - Enviar email de resultado
  - Generar reporte de discrepancias
  - Marcar notification_sent=True

- [x] **4.7** Crear `src/agent/nodes/__init__.py`
  - Exportar todos los nodos

- [x] **4.8** Crear `src/agent/graph.py`
  - Definir `StateGraph(ProctorState)`
  - Agregar todos los nodos
  - Definir edges condicionales
  - Implementar `interrupt_before=["action_node"]`
  - Función `create_proctor_graph()`

---

## FASE 5: TESTS UNITARIOS ✓

- [x] **5.1** Crear `tests/conftest.py`
  - Fixtures para modelos de prueba
  - Fixture para estado inicial
  - Mock de servicios externos

- [x] **5.2** Crear `tests/test_models.py`
  - Test InvoiceModel validación estricta
  - Test PurchaseOrderModel
  - Test DiscrepancyModel
  - Test validadores de totales
  - Test casos de error (datos inválidos)

- [x] **5.3** Crear `tests/test_reasoning.py`
  - Test detección de quantity_mismatch
  - Test detección de price_mismatch
  - Test detección de sku_not_found
  - Test cálculo de confidence_score
  - Test determinación de human_approval
  - Test caso sin discrepancias

- [x] **5.4** Crear `tests/test_graph.py`
  - Test flujo completo sin discrepancias
  - Test flujo con discrepancias menores (auto-approve)
  - Test flujo con discrepancias mayores (human review)
  - Test interrupt antes de ActionNode
  - Test manejo de errores

---

## FASE 6: MAIN & CLI ✓

- [x] **6.1** Crear `src/main.py`
  - Entry point del agente
  - Cargar configuración
  - Crear grafo
  - Simular ejecución con datos de prueba
  - Mostrar resultados en consola

- [x] **6.2** Crear `data/samples/sample_invoice.json`
  - Factura de ejemplo para testing

- [x] **6.3** Crear `data/samples/sample_po.json`
  - Orden de compra de ejemplo

- [x] **6.4** Crear `data/samples/sample_invoice_with_errors.json`
  - Factura con discrepancias intencionales

- [x] **6.5** Implementar CLI interactivo
  - Mostrar estado actual
  - Simular input humano para aprobación
  - Mostrar logs en tiempo real

---

## FASE 7: POLISH & DOCS

- [ ] **7.1** Agregar type hints completos

- [ ] **7.2** Agregar docstrings a todas las funciones

- [ ] **7.3** Crear `CONTRIBUTING.md`

- [ ] **7.4** Ejecutar tests y verificar coverage > 80%

- [ ] **7.5** Lint con ruff/black

---

## NOTAS TÉCNICAS

### Prioridades
1. **P0**: Modelos Pydantic + State (Base de todo)
2. **P1**: Nodos Ingest + Reasoning (Core logic)
3. **P2**: Grafo + Human-in-the-loop
4. **P3**: Tests + Main

### Dependencias Críticas
- `langgraph` para orquestación de estados
- `pydantic v2` para validación estricta
- `structlog` para logging estructurado

### Riesgos
- Complejidad del human-in-the-loop en CLI
- Manejo de estados inconsistentes
- Performance con documentos grandes

---

*Última actualización: 2026-01-19*
*Estado: FASE 1-6 COMPLETADAS*
