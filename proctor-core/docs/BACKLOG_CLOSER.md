# PROCTOR Backlog - The Closer Module

> **3-Way Match Persistence & Monthly Reporting**  
> *Versión: 1.0.0*

---

## Resumen de Fases

| Fase | Descripción | Prioridad | Estimación |
|------|-------------|-----------|------------|
| **C1** | Migraciones SQL (Schema) | Alta | 1-2 hrs |
| **C2** | StorageService (S3/Supabase) | Alta | 2-3 hrs |
| **C3** | ReconciliationService (CRUD) | Alta | 2-3 hrs |
| **C4** | Templates HTML/CSS (PDF) | Media | 2-3 hrs |
| **C5** | ExcelGenerator + PDFGenerator | Media | 3-4 hrs |
| **C6** | MonthlyReporter (Orquestador) | Media | 2-3 hrs |
| **C7** | Cron Job / Celery Task | Media | 1-2 hrs |
| **C8** | Tests de Integración | Media | 2-3 hrs |

---

## FASE C1: MIGRACIONES SQL

### C1.1 Migración: Tabla `vendors`
- [ ] Crear archivo `migrations/002_create_vendors.sql`
  - Tabla vendors con campos de identificación
  - Métricas calculadas (total_cases, quality_score)
  - Índices en tenant_id, vendor_code, tax_id
  - Trigger para updated_at

### C1.2 Migración: Tabla `reconciliation_cases`
- [ ] Crear archivo `migrations/003_create_reconciliation_cases.sql`
  - Tabla maestra del 3-Way Match
  - Campos para PO, GRN, Invoice
  - Columnas calculadas (fiscal_year, fiscal_month)
  - JSONB para discrepancies
  - Índices para queries mensuales
  - FK a tenants y vendors

### C1.3 Migración: Tabla `stored_documents`
- [ ] Crear archivo `migrations/004_create_stored_documents.sql`
  - Registro de documentos en Object Storage
  - Campos: storage_url, file_hash_sha256
  - Signed URL con expiración
  - FK a reconciliation_cases

### C1.4 Migración: Tabla `case_history`
- [ ] Crear archivo `migrations/005_create_case_history.sql`
  - Audit trail inmutable
  - Campos: action, actor, previous_value, new_value
  - Índice en case_id + created_at

### C1.5 Migración: Tabla `monthly_reports`
- [ ] Crear archivo `migrations/006_create_monthly_reports.sql`
  - Registro de reportes generados
  - Campos: pdf_url, excel_url, file_hash
  - KPIs snapshot del periodo
  - Unique constraint (tenant, year, month, type)

### C1.6 Migración: Views de Reporting
- [ ] Crear archivo `migrations/007_create_report_views.sql`
  - `v_vendor_monthly_summary`
  - `v_tenant_monthly_kpis`

---

## FASE C2: STORAGE SERVICE

### C2.1 Configuración de Storage
- [ ] Agregar settings en `app/core/config.py`:
  ```python
  storage_provider: Literal["supabase", "s3", "local"] = "supabase"
  storage_bucket: str = "proctor-documents"
  supabase_url: HttpUrl | None
  supabase_key: SecretStr | None
  aws_access_key: SecretStr | None
  aws_secret_key: SecretStr | None
  aws_region: str = "us-east-1"
  ```

### C2.2 Base Storage Interface
- [ ] Crear `app/services/storage/base.py`:
  - Abstract class `BaseStorageService`
  - Métodos: `upload`, `download`, `get_signed_url`, `delete`
  - Path builder según convención

### C2.3 Supabase Storage Adapter
- [ ] Crear `app/services/storage/supabase.py`:
  - `SupabaseStorageService(BaseStorageService)`
  - Upload con `supabase-py`
  - Generación de signed URLs
  - Manejo de buckets públicos/privados

### C2.4 S3 Storage Adapter
- [ ] Crear `app/services/storage/s3.py`:
  - `S3StorageService(BaseStorageService)`
  - Upload con `boto3`
  - Presigned URLs con expiración
  - Configuración de ACL

### C2.5 Storage Factory
- [ ] Crear `app/services/storage/factory.py`:
  - `StorageFactory.get_service(provider: str)`
  - Selección automática según config

### C2.6 Document Service
- [ ] Crear `app/services/documents.py`:
  - `DocumentService` class
  - `upload_document(file, case_id, doc_type) -> StoredDocument`
  - `get_document_url(doc_id, signed=True)`
  - `calculate_file_hash(content: bytes) -> str`
  - Registro en tabla `stored_documents`

---

## FASE C3: RECONCILIATION SERVICE

### C3.1 Repository Layer
- [ ] Crear `app/db/repositories/reconciliation.py`:
  - `ReconciliationRepository` class
  - `create_case(data) -> ReconciliationCase`
  - `get_by_id(case_id) -> ReconciliationCase`
  - `get_by_trace_id(trace_id) -> ReconciliationCase`
  - `list_by_tenant(tenant_id, filters) -> list`
  - `update_status(case_id, status, resolution)`
  - `add_history_event(case_id, action, actor, details)`

### C3.2 Vendor Repository
- [ ] Crear `app/db/repositories/vendors.py`:
  - `VendorRepository` class
  - `get_or_create(tenant_id, vendor_code, name)`
  - `update_metrics(vendor_id)` — recalcular scores
  - `list_by_tenant(tenant_id)`

### C3.3 Reconciliation Service
- [ ] Crear `app/services/reconciliation.py`:
  - `ReconciliationService` class
  - `create_case_from_proctor_result(state, tenant_id)`
  - `attach_documents(case_id, files: dict)`
  - `resolve_case(case_id, resolution, actor)`
  - `get_case_with_documents(case_id)`

### C3.4 Integración con ProctorService
- [ ] Modificar `app/services/proctor.py`:
  - Después de `process_invoice()`, llamar a:
    ```python
    recon_service.create_case_from_proctor_result(
        state=result_state,
        tenant_id=tenant.tenant_id,
    )
    ```
  - Subir documentos originales a storage

---

## FASE C4: TEMPLATES PDF

### C4.1 Estructura de Templates
- [ ] Crear directorio `app/templates/reports/`
  ```
  app/templates/reports/
  ├── monthly_report.html       # Template principal
  ├── partials/
  │   ├── header.html           # Header con logo
  │   ├── kpi_grid.html         # Grid de KPIs
  │   ├── vendor_table.html     # Tabla de vendors
  │   └── footer.html           # Footer con hash
  └── styles/
      └── report.css            # Estilos corporativos
  ```

### C4.2 Template Base
- [ ] Crear `monthly_report.html`:
  - Layout A4 para PDF
  - Secciones: Header, Executive Summary, Discrepancy Analysis, Vendor Scorecard
  - Footer con hash de integridad
  - Paginación automática

### C4.3 Estilos CSS
- [ ] Crear `report.css`:
  - Diseño minimalista blanco y negro
  - Branding ORTHOGONAL
  - Estilos para tablas, KPIs, grades
  - Media queries para @page

### C4.4 Assets
- [ ] Agregar logo ORTHOGONAL (SVG o PNG base64)
- [ ] Fuentes embebidas si necesario

---

## FASE C5: GENERADORES

### C5.1 Data Aggregator
- [ ] Crear `app/services/closer/aggregator.py`:
  - `DataAggregator` class
  - `get_cases_dataframe(year, month) -> pd.DataFrame`
  - `get_vendor_summary(year, month) -> pd.DataFrame`
  - `get_kpis(year, month) -> dict`
  - `get_discrepancy_analysis(year, month) -> dict`

### C5.2 Excel Generator
- [ ] Crear `app/services/closer/excel.py`:
  - `ExcelGenerator` class
  - Hoja 1: Executive Summary
  - Hoja 2: All Cases (con hipervínculos a documentos)
  - Hoja 3: Vendor Scorecard
  - Hoja 4: Discrepancy Analysis
  - Hoja 5: Metadata (versión agente, hash, timestamp)
  - Estilos corporativos con openpyxl

### C5.3 PDF Generator
- [ ] Crear `app/services/closer/pdf.py`:
  - `PDFGenerator` class
  - Renderizado con Jinja2
  - Generación con WeasyPrint
  - Cálculo de hash SHA-256 de datos
  - Cálculo de hash SHA-256 del PDF generado
  - Inclusión del hash en footer

### C5.4 Hash Calculator
- [ ] Crear `app/services/closer/integrity.py`:
  - `calculate_data_hash(kpis, vendors) -> str`
  - `calculate_file_hash(file_path) -> str`
  - `verify_report_integrity(pdf_path, expected_hash) -> bool`

---

## FASE C6: MONTHLY REPORTER

### C6.1 Reporter Orchestrator
- [ ] Crear `app/services/closer/reporter.py`:
  - `MonthlyReporter` class principal
  - Orquesta: Aggregator → Excel → PDF → Storage → Email
  - `generate_monthly_close(year, month) -> ReportResult`
  - `regenerate_report(year, month, reason) -> ReportResult`
  - Transacción: todo o nada

### C6.2 Report Email Service
- [ ] Crear `app/services/closer/email.py`:
  - `ReportEmailService` class
  - Template HTML para email
  - Adjuntar PDF y Excel
  - Envío SMTP o AWS SES
  - Logging de envío

### C6.3 Report Storage
- [ ] Implementar guardado de reportes:
  - Upload PDF y Excel a storage
  - Registro en tabla `monthly_reports`
  - Guardar hashes de integridad

### C6.4 Modelos de Respuesta
- [ ] Crear `app/models/closer.py`:
  - `ReportResult` dataclass
  - `ReportKPIs` model
  - `VendorScore` model

---

## FASE C7: CRON JOB

### C7.1 Celery Setup
- [ ] Configurar Celery en `app/core/celery.py`:
  - Broker: Redis
  - Result backend: Redis
  - Task serializer: JSON
  - Timezone configuración

### C7.2 Task: Monthly Close
- [ ] Crear `app/tasks/monthly_close.py`:
  - `@celery.task generate_monthly_close(tenant_id=None)`
  - Si tenant_id=None, procesa todos los tenants activos
  - Calcular mes anterior automáticamente
  - Retry policy con backoff exponencial
  - Logging detallado

### C7.3 Celery Beat Schedule
- [ ] Configurar schedule en `app/core/celery.py`:
  ```python
  beat_schedule = {
      'monthly-close-all-tenants': {
          'task': 'app.tasks.monthly_close.generate_monthly_close',
          'schedule': crontab(hour=6, minute=0, day_of_month=1),
      },
  }
  ```

### C7.4 API Endpoint Manual
- [ ] Agregar endpoint en `app/api/v1/admin.py`:
  - `POST /v1/admin/reports/generate`
  - Body: `{ "tenant_id": "...", "year": 2026, "month": 1 }`
  - Para generación manual/regeneración

### C7.5 Docker Services
- [ ] Agregar a `docker-compose.yml`:
  - Service: `celery-worker`
  - Service: `celery-beat`
  - Volúmenes compartidos para archivos temporales

---

## FASE C8: TESTS

### C8.1 Test Fixtures
- [ ] Agregar fixtures en `tests/conftest.py`:
  - `sample_reconciliation_case`
  - `sample_vendor`
  - `sample_stored_document`
  - `mock_storage_service`

### C8.2 Test Repositories
- [ ] Crear `tests/test_reconciliation_repo.py`:
  - Test CRUD de casos
  - Test filtros por fecha
  - Test history events

### C8.3 Test Generators
- [ ] Crear `tests/test_excel_generator.py`:
  - Test generación de Excel válido
  - Test hipervínculos funcionales
  - Test hoja Metadata

- [ ] Crear `tests/test_pdf_generator.py`:
  - Test generación de PDF válido
  - Test hash de integridad
  - Test renderizado de template

### C8.4 Test MonthlyReporter
- [ ] Crear `tests/test_monthly_reporter.py`:
  - Test flujo completo
  - Test con tenant sin casos
  - Test regeneración

### C8.5 Test Storage
- [ ] Crear `tests/test_storage_service.py`:
  - Test upload/download
  - Test signed URLs
  - Test hash calculation

---

## Dependencias Adicionales

Agregar a `requirements.txt`:

```txt
# Data Processing
pandas>=2.0.0
openpyxl>=3.1.0

# PDF Generation
weasyprint>=60.0
jinja2>=3.1.0

# Task Queue
celery[redis]>=5.3.0

# Storage
supabase>=2.0.0
boto3>=1.34.0
```

---

## Criterios de Aceptación

### C1-C3 (Data Layer)
- [ ] Migraciones ejecutan sin errores
- [ ] Casos se persisten con todos los campos
- [ ] Documentos se suben a storage correctamente
- [ ] URLs firmadas funcionan

### C4-C6 (Reporting)
- [ ] Excel tiene 5 hojas con datos correctos
- [ ] Hipervínculos en Excel abren documentos
- [ ] PDF tiene diseño profesional
- [ ] Hash SHA-256 aparece en footer del PDF
- [ ] Email llega con ambos adjuntos

### C7-C8 (Automation)
- [ ] Cron ejecuta el día 1 a las 6:00 AM
- [ ] Endpoint manual genera reporte on-demand
- [ ] Tests pasan al 100%

---

## Estructura Final de Archivos

```
app/
├── services/
│   ├── storage/
│   │   ├── __init__.py
│   │   ├── base.py           # BaseStorageService
│   │   ├── supabase.py       # SupabaseStorageService
│   │   ├── s3.py             # S3StorageService
│   │   └── factory.py        # StorageFactory
│   ├── closer/
│   │   ├── __init__.py
│   │   ├── aggregator.py     # DataAggregator
│   │   ├── excel.py          # ExcelGenerator
│   │   ├── pdf.py            # PDFGenerator
│   │   ├── email.py          # ReportEmailService
│   │   ├── integrity.py      # Hash utilities
│   │   └── reporter.py       # MonthlyReporter
│   ├── reconciliation.py     # ReconciliationService
│   └── documents.py          # DocumentService
├── db/
│   └── repositories/
│       ├── reconciliation.py
│       └── vendors.py
├── tasks/
│   └── monthly_close.py      # Celery task
├── templates/
│   └── reports/
│       ├── monthly_report.html
│       └── styles/
│           └── report.css
└── models/
    └── closer.py             # ReportResult, etc.

migrations/
├── 002_create_vendors.sql
├── 003_create_reconciliation_cases.sql
├── 004_create_stored_documents.sql
├── 005_create_case_history.sql
├── 006_create_monthly_reports.sql
└── 007_create_report_views.sql
```

---

## Notas de Seguridad

1. **Credenciales de Storage:** Nunca hardcodear, usar variables de entorno
2. **Signed URLs:** Expiración máxima de 1 hora para documentos sensibles
3. **Hash de Integridad:** El hash en el PDF es evidencia legal de no-alteración
4. **Email:** Usar TLS para envío SMTP
5. **Audit Trail:** La tabla `case_history` es append-only, nunca DELETE

---

*Última actualización: 2026-01-19*
