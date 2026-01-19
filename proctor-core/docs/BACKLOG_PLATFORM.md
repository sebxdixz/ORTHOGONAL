# PROCTOR Platform Backlog

> **Delivery Layer** - Tareas de implementación para API Multi-tenant  
> *Versión: 1.0.0*

---

## Resumen de Fases

| Fase | Descripción | Prioridad | Estimación |
|------|-------------|-----------|------------|
| **P1** | FastAPI Setup + Auth Middleware | Alta | 2-3 hrs |
| **P2** | Tenant Service + Database | Alta | 2-3 hrs |
| **P3** | Adapter Pattern (Base + Factory) | Alta | 2-3 hrs |
| **P4** | API Endpoints | Alta | 2-3 hrs |
| **P5** | Context Injection en LangGraph | Media | 1-2 hrs |
| **P6** | Docker + Deployment | Media | 1-2 hrs |
| **P7** | Tests de Integración | Media | 2-3 hrs |

---

## FASE P1: FASTAPI SETUP + MIDDLEWARE ✓

### P1.1 Estructura de Carpetas
- [x] Crear estructura `/app` para la API:
  ```
  proctor-core/
  ├── src/                    # Agent Core (existente)
  ├── app/                    # API Platform (nuevo)
  │   ├── __init__.py
  │   ├── main.py             # FastAPI app factory
  │   ├── api/
  │   │   ├── __init__.py
  │   │   ├── v1/
  │   │   │   ├── __init__.py
  │   │   │   ├── router.py   # Router principal v1
  │   │   │   ├── ingest.py   # Endpoints de ingesta
  │   │   │   ├── health.py   # Health checks
  │   │   │   └── admin.py    # Endpoints admin
  │   │   └── deps.py         # Dependencies comunes
  │   ├── core/
  │   │   ├── __init__.py
  │   │   ├── config.py       # Settings de la API
  │   │   ├── security.py     # Auth, API Keys
  │   │   └── exceptions.py   # HTTP Exceptions
  │   ├── middleware/
  │   │   ├── __init__.py
  │   │   ├── tenant.py       # Tenant resolution
  │   │   ├── logging.py      # Request logging
  │   │   └── rate_limit.py   # Rate limiting
  │   ├── services/
  │   │   ├── __init__.py
  │   │   ├── tenant.py       # TenantService
  │   │   ├── invoice.py      # InvoiceService
  │   │   └── proctor.py      # ProctorService (orquestador)
  │   ├── adapters/
  │   │   ├── __init__.py
  │   │   ├── base.py         # BaseERPConnector ABC
  │   │   ├── factory.py      # ConnectorFactory
  │   │   ├── sap_b1.py       # SAP Business One
  │   │   ├── softland.py     # Softland
  │   │   ├── odoo.py         # Odoo
  │   │   └── mock.py         # Mock para testing
  │   ├── models/
  │   │   ├── __init__.py
  │   │   ├── tenant.py       # TenantConfig, ERPConfig
  │   │   ├── requests.py     # Request DTOs
  │   │   └── responses.py    # Response DTOs
  │   └── db/
  │       ├── __init__.py
  │       ├── session.py      # Database session
  │       └── repositories/
  │           └── tenant.py   # TenantRepository
  └── tests/
      └── api/                # Tests de API
  ```

### P1.2 FastAPI App Factory
- [x] Crear `app/main.py` con:
  - FastAPI app con metadata (title, version, docs)
  - CORS middleware configurado
  - Exception handlers globales
  - Startup/shutdown events
  - Router mounting

### P1.3 Configuration
- [x] Crear `app/core/config.py`:
  - `APISettings` (Pydantic Settings)
  - Variables: `DATABASE_URL`, `REDIS_URL`, `API_VERSION`
  - Rate limit settings
  - CORS origins

### P1.4 Logging Middleware
- [x] Crear `app/middleware/logging.py`:
  - Generar `request_id` si no existe
  - Log de entrada (method, path, tenant_id)
  - Log de salida (status_code, duration_ms)
  - Bind `request_id` a structlog context

### P1.5 Exception Handlers
- [x] Crear `app/core/exceptions.py`:
  - `APIError` base class
  - Handlers para `ValidationError`, `HTTPException`
  - Formato de error consistente (code, message, details)

---

## FASE P2: TENANT SERVICE + DATABASE ✓

### P2.1 Database Setup
- [x] Configurar conexión a Supabase/PostgreSQL
- [ ] Crear `app/db/session.py`:
  - AsyncSession factory
  - Connection pooling
  - Dependency para inyectar session

### P2.2 Tenant Models (DB)
- [x] Crear schema SQL para tabla `tenants`:
  ```sql
  CREATE TABLE tenants (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(255) NOT NULL,
    slug VARCHAR(100) UNIQUE NOT NULL,
    api_key_live VARCHAR(64) UNIQUE NOT NULL,
    api_key_test VARCHAR(64) UNIQUE,
    config JSONB NOT NULL,
    is_active BOOLEAN DEFAULT true,
    plan VARCHAR(50) DEFAULT 'pro',
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
  );
  
  CREATE INDEX idx_tenants_api_key_live ON tenants(api_key_live);
  CREATE INDEX idx_tenants_api_key_test ON tenants(api_key_test);
  CREATE INDEX idx_tenants_slug ON tenants(slug);
  ```

### P2.3 Tenant Repository
- [x] Crear `app/db/repositories/tenant.py`:
  - `get_by_api_key(api_key: str) -> Tenant | None`
  - `get_by_id(tenant_id: str) -> Tenant | None`
  - `create(data: TenantCreate) -> Tenant`
  - `update(tenant_id: str, data: TenantUpdate) -> Tenant`
  - Cache con Redis (opcional)

### P2.4 Tenant Service
- [x] Crear `app/services/tenant.py`:
  - `TenantService` class
  - `resolve_tenant(api_key: str) -> TenantConfig`
  - `validate_permissions(tenant: Tenant, action: str) -> bool`
  - Decrypt credentials antes de retornar

### P2.5 Tenant Middleware
- [x] Crear `app/middleware/tenant.py`:
  - Extraer `X-API-Key` del header
  - Llamar a `TenantService.resolve_tenant()`
  - Inyectar `TenantConfig` en `request.state`
  - Manejar errores (401, 403)

---

## FASE P3: ADAPTER PATTERN ✓

### P3.1 Base Connector (ABC)
- [x] Crear `app/adapters/base.py`:
  - `BaseERPConnector` abstract class
  - Métodos abstractos: `connect`, `disconnect`, `health_check`
  - Métodos abstractos: `get_purchase_order`, `get_invoice`
  - Métodos abstractos: `create_invoice`, `check_duplicate`
  - Context manager (`__aenter__`, `__aexit__`)

### P3.2 Connector Factory
- [x] Crear `app/adapters/factory.py`:
  - `ConnectorFactory` class
  - Registry de conectores por `ERPType`
  - `get_connector(config: ERPConfig) -> BaseERPConnector`
  - `register_connector(erp_type, class)` para extensibilidad

### P3.3 Mock Connector
- [x] Crear `app/adapters/mock.py`:
  - `MockERPConnector` (para testing y demos)
  - Datos de prueba hardcodeados
  - Simular latencia configurable

### P3.4 SAP B1 Connector (Stub)
- [ ] Crear `app/adapters/sap_b1.py`: (Pendiente - requiere acceso a SAP)
  - `SAPBusinessOneConnector` implementación
  - Login con Service Layer
  - Mapeo de campos SAP → PROCTOR
  - Manejo de sesiones

### P3.5 Softland Connector (Stub)
- [ ] Crear `app/adapters/softland.py`: (Pendiente - requiere acceso a Softland)
  - `SoftlandConnector` implementación básica
  - Placeholder para integración real

---

## FASE P4: API ENDPOINTS ✓

### P4.1 Health Endpoint
- [x] Crear `app/api/v1/health.py`:
  - `GET /v1/health` — público
  - Checks: database, redis, llm_provider
  - Response: status, version, checks, timestamp

### P4.2 Ingest Endpoints
- [x] Crear `app/api/v1/ingest.py`:
  - `POST /v1/ingest/invoice`
    - Recibir file (multipart)
    - Validar tipo de archivo
    - Extraer metadata
    - Llamar a `ProctorService`
    - Retornar resultado o 202 (async)
  - `GET /v1/ingest/invoice/{trace_id}/status`
    - Consultar estado de procesamiento
  - `POST /v1/ingest/invoice/{trace_id}/decision`
    - Recibir decisión humana

### P4.3 Admin Endpoints
- [x] Crear `app/api/v1/admin.py`:
  - Middleware de permisos admin
  - `POST /v1/admin/tenant` — crear tenant
  - `GET /v1/admin/tenant/{id}` — obtener tenant
  - `PATCH /v1/admin/tenant/{id}` — actualizar tenant
  - `DELETE /v1/admin/tenant/{id}` — desactivar tenant

### P4.4 Request/Response Models
- [x] Crear `app/models/requests.py`:
  - `IngestInvoiceRequest`
  - `HumanDecisionRequest`
  - `CreateTenantRequest`
  - `UpdateTenantRequest`
- [x] Crear `app/models/responses.py`:
  - `IngestResponse`
  - `HealthResponse`
  - `TenantResponse`
  - `ErrorResponse`

---

## FASE P5: CONTEXT INJECTION ✓

### P5.1 Proctor Service
- [x] Crear `app/services/proctor.py`:
  - `ProctorService` class
  - `process_invoice(file, tenant_config) -> ProcessResult`
  - Crear grafo con config inyectada
  - Manejar Human-in-the-loop state

### P5.2 Modificar Agent State
- [x] Actualizar `src/agent/state.py`:
  - Agregar campo `tenant_config: dict | None`
  - Helper para extraer thresholds del tenant

### P5.3 Modificar Graph Factory
- [x] Actualizar `src/agent/graph.py`:
  - `create_proctor_graph(tenant_config: TenantConfig | None)`
  - Inyectar config en initial state
  - Pasar thresholds a nodos

### P5.4 Modificar Reasoning Node
- [x] Actualizar `src/agent/nodes/reasoning.py`:
  - Obtener connector via Factory
  - Usar thresholds del tenant
  - `ConnectorFactory.get_connector(state["tenant_config"].erp)`

---

## FASE P6: DOCKER + DEPLOYMENT ✓

### P6.1 Dockerfile
- [x] Crear `Dockerfile`:
  ```dockerfile
  FROM python:3.11-slim
  
  WORKDIR /app
  
  # Instalar dependencias del sistema
  RUN apt-get update && apt-get install -y --no-install-recommends \
      build-essential \
      && rm -rf /var/lib/apt/lists/*
  
  # Copiar requirements e instalar
  COPY requirements.txt .
  RUN pip install --no-cache-dir -r requirements.txt
  
  # Copiar código
  COPY src/ ./src/
  COPY app/ ./app/
  
  # Variables de entorno
  ENV PYTHONPATH=/app
  ENV PYTHONUNBUFFERED=1
  
  # Exponer puerto
  EXPOSE 8000
  
  # Comando de inicio
  CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
  ```

### P6.2 Docker Compose (Dev)
- [x] Crear `docker-compose.yml`:
  - Service: `api` (FastAPI)
  - Service: `postgres` (Database)
  - Service: `redis` (Cache/Rate Limit)
  - Volumes para persistencia

### P6.3 Production Config
- [x] Crear `docker-compose.prod.yml`:
  - Multi-stage build
  - Gunicorn + Uvicorn workers
  - Health checks
  - Resource limits

### P6.4 Railway/Render Config
- [ ] Crear `railway.json` o `render.yaml`: (Pendiente)
  - Build commands
  - Start command
  - Environment variables
  - Health check endpoint

---

## FASE P7: TESTS DE INTEGRACIÓN ✓

### P7.1 Test Setup
- [x] Crear `tests/api/conftest.py`:
  - Test client (httpx AsyncClient)
  - Test database (SQLite in-memory)
  - Fixtures para tenants de prueba
  - Mock de servicios externos

### P7.2 Health Tests
- [x] Crear `tests/api/test_health.py`:
  - Test `GET /v1/health` returns 200
  - Test health con DB down → 503

### P7.3 Auth Tests
- [x] Crear `tests/api/test_auth.py`:
  - Test request sin API Key → 401
  - Test API Key inválida → 401
  - Test tenant deshabilitado → 403
  - Test API Key válida → permite acceso

### P7.4 Ingest Tests
- [x] Crear `tests/api/test_ingest.py`:
  - Test upload PDF válido → 200
  - Test archivo inválido → 400
  - Test invoice sin discrepancias → auto_approved
  - Test invoice con discrepancias → pending_approval
  - Test human decision → actualiza estado

### P7.5 Adapter Tests
- [x] Crear `tests/api/test_admin.py`:
  - Test ConnectorFactory crea conector correcto
  - Test MockConnector retorna datos esperados
  - Test conector desconocido → ValueError

---

## Dependencias Adicionales

Agregar a `requirements.txt`:

```txt
# API Framework
fastapi>=0.109.0
uvicorn[standard]>=0.27.0
python-multipart>=0.0.6

# Database
asyncpg>=0.29.0
sqlalchemy[asyncio]>=2.0.0

# Cache
redis>=5.0.0

# Security
python-jose[cryptography]>=3.3.0
passlib[bcrypt]>=1.7.4

# HTTP Client (para conectores)
httpx>=0.27.0

# Validation
email-validator>=2.1.0

# Testing
pytest-httpx>=0.28.0
```

---

## Criterios de Aceptación

### P1-P4 (MVP)
- [ ] `GET /v1/health` responde 200
- [ ] `POST /v1/ingest/invoice` con API Key válida procesa PDF
- [ ] Tenant se carga dinámicamente desde DB
- [ ] Respuesta incluye `trace_id` para trazabilidad

### P5 (Integración)
- [ ] El grafo PROCTOR usa thresholds del tenant
- [ ] El conector de ERP se instancia según `erp_type` del tenant
- [ ] Logs incluyen `tenant_id` y `trace_id`

### P6-P7 (Production Ready)
- [ ] Docker build exitoso
- [ ] Health check funciona en container
- [ ] Tests de integración pasan al 100%
- [ ] Rate limiting funciona correctamente

---

## Notas de Seguridad

1. **NUNCA** loguear credenciales de ERP
2. **SIEMPRE** validar `Content-Type` de archivos
3. **SIEMPRE** sanitizar input del usuario
4. Credenciales en DB deben estar encriptadas
5. API Keys deben tener hash en DB (comparar con timing-safe)

---

*Última actualización: 2026-01-19*
