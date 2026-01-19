# PROCTOR API Design

> **Delivery Layer** - FastAPI Gateway para el Agente PROCTOR  
> *Versión: 1.0.0*

---

## Resumen Ejecutivo

Esta API expone el agente PROCTOR como un servicio Multi-tenant. Cada cliente (Tenant) tiene su propia configuración de ERP, umbrales de tolerancia y credenciales, cargadas dinámicamente desde la base de datos.

---

## Principios de Diseño

| Principio | Implementación |
|-----------|----------------|
| **Multi-Tenancy** | Identificación por `X-API-Key` header |
| **Config Injection** | TenantConfig se inyecta en el State de LangGraph |
| **Stateless** | Sin sesiones. Cada request es independiente |
| **Async-First** | Todos los endpoints son `async def` |
| **Observability** | Request ID en todos los logs y responses |

---

## Autenticación

### Header de API Key

```http
X-API-Key: pk_live_xxxxxxxxxxxxxxxxxxxx
```

**Formato de API Keys:**
- `pk_live_*` — Producción
- `pk_test_*` — Sandbox/Testing
- `pk_admin_*` — Endpoints administrativos

### Flujo de Autenticación

```
┌─────────────┐      ┌─────────────┐      ┌─────────────┐
│   Request   │─────▶│  Middleware │─────▶│  Database   │
│  + API Key  │      │  Validate   │      │  Lookup     │
└─────────────┘      └─────────────┘      └─────────────┘
                            │                    │
                            │                    ▼
                            │            ┌─────────────┐
                            │            │ TenantConfig│
                            │            │   Loaded    │
                            │            └─────────────┘
                            │                    │
                            ▼                    ▼
                     ┌─────────────────────────────────┐
                     │   Request Context con Config    │
                     └─────────────────────────────────┘
```

### Respuestas de Error de Auth

| Status | Código | Descripción |
|--------|--------|-------------|
| `401` | `MISSING_API_KEY` | Header X-API-Key no presente |
| `401` | `INVALID_API_KEY` | API Key no encontrada en DB |
| `403` | `API_KEY_DISABLED` | Tenant deshabilitado |
| `403` | `INSUFFICIENT_PERMISSIONS` | Key sin permisos para endpoint |

---

## Endpoints

### Base URL

```
Production: https://api.orthogonal.io/proctor/v1
Staging:    https://api-staging.orthogonal.io/proctor/v1
```

---

## 1. Health Check

### `GET /v1/health`

Endpoint público para verificación de disponibilidad (Kubernetes probes, Railway healthchecks).

**Request:**
```http
GET /v1/health HTTP/1.1
Host: api.orthogonal.io
```

**Response: 200 OK**
```json
{
  "status": "healthy",
  "version": "1.0.0",
  "timestamp": "2026-01-19T19:30:00Z",
  "checks": {
    "database": "ok",
    "redis": "ok",
    "llm_provider": "ok"
  }
}
```

**Response: 503 Service Unavailable**
```json
{
  "status": "unhealthy",
  "version": "1.0.0",
  "timestamp": "2026-01-19T19:30:00Z",
  "checks": {
    "database": "ok",
    "redis": "error",
    "llm_provider": "ok"
  },
  "error": "Redis connection failed"
}
```

---

## 2. Invoice Ingestion (Principal)

### `POST /v1/ingest/invoice`

Endpoint principal. Recibe un documento (PDF/imagen) y metadata, ejecuta el agente PROCTOR, y retorna el resultado del análisis.

**Request Headers:**
```http
POST /v1/ingest/invoice HTTP/1.1
Host: api.orthogonal.io
X-API-Key: pk_live_xxxxxxxxxxxxxxxxxxxx
Content-Type: multipart/form-data
X-Request-ID: req_abc123 (opcional, generado si no se envía)
```

**Request Body (multipart/form-data):**

| Campo | Tipo | Requerido | Descripción |
|-------|------|-----------|-------------|
| `file` | File | Sí | Documento PDF o imagen (PNG, JPG, WEBP) |
| `po_reference` | String | No | Referencia manual al PO (si no está en el documento) |
| `metadata` | JSON String | No | Metadata adicional del cliente |
| `callback_url` | URL | No | Webhook para notificación async |
| `priority` | Enum | No | `low`, `normal`, `high` (default: `normal`) |

**Ejemplo cURL:**
```bash
curl -X POST https://api.orthogonal.io/proctor/v1/ingest/invoice \
  -H "X-API-Key: pk_live_xxxxxxxxxxxxxxxxxxxx" \
  -F "file=@invoice_001.pdf" \
  -F "po_reference=PO-2024001" \
  -F 'metadata={"department": "purchasing", "requester": "john.doe"}'
```

**Response: 200 OK (Procesamiento Exitoso)**
```json
{
  "request_id": "req_abc123",
  "trace_id": "trc_7f8a9b0c-1234-5678-9abc-def012345678",
  "status": "completed",
  "result": {
    "decision": "auto_approved",
    "confidence_score": 0.95,
    "invoice": {
      "invoice_number": "INV-2024001",
      "vendor_name": "Acme Supplies Inc.",
      "total": "7250.00",
      "currency": "USD",
      "line_items_count": 3
    },
    "purchase_order": {
      "po_number": "PO-2024001",
      "matched": true,
      "total": "7250.00"
    },
    "discrepancies": [],
    "processing_time_ms": 2450
  },
  "created_at": "2026-01-19T19:30:00Z"
}
```

**Response: 200 OK (Requiere Aprobación Humana)**
```json
{
  "request_id": "req_abc123",
  "trace_id": "trc_7f8a9b0c-1234-5678-9abc-def012345678",
  "status": "pending_approval",
  "result": {
    "decision": "human_review_required",
    "confidence_score": 0.65,
    "invoice": {
      "invoice_number": "INV-2024002",
      "vendor_name": "Acme Supplies Inc.",
      "total": "7650.00",
      "currency": "USD"
    },
    "purchase_order": {
      "po_number": "PO-2024001",
      "matched": true,
      "total": "7250.00"
    },
    "discrepancies": [
      {
        "type": "quantity_mismatch",
        "severity": "medium",
        "field": "line_items[0].quantity",
        "expected": "100",
        "actual": "110",
        "difference": "+10 (+10.00%)"
      },
      {
        "type": "price_mismatch",
        "severity": "medium",
        "field": "line_items[1].unit_price",
        "expected": "45.00",
        "actual": "48.00",
        "difference": "+3.00 (+6.67%)"
      }
    ],
    "approval_url": "https://app.orthogonal.io/approval/trc_7f8a9b0c",
    "expires_at": "2026-01-20T19:30:00Z"
  },
  "created_at": "2026-01-19T19:30:00Z"
}
```

**Response: 202 Accepted (Procesamiento Async)**
```json
{
  "request_id": "req_abc123",
  "trace_id": "trc_7f8a9b0c-1234-5678-9abc-def012345678",
  "status": "processing",
  "message": "Invoice queued for processing",
  "callback_url": "https://client.com/webhook/proctor",
  "status_url": "/v1/ingest/invoice/trc_7f8a9b0c/status",
  "created_at": "2026-01-19T19:30:00Z"
}
```

**Response: 400 Bad Request**
```json
{
  "request_id": "req_abc123",
  "error": {
    "code": "INVALID_FILE_TYPE",
    "message": "File type 'application/zip' is not supported",
    "details": {
      "supported_types": ["application/pdf", "image/png", "image/jpeg", "image/webp"]
    }
  }
}
```

**Response: 422 Unprocessable Entity**
```json
{
  "request_id": "req_abc123",
  "error": {
    "code": "OCR_EXTRACTION_FAILED",
    "message": "Could not extract invoice data from document",
    "details": {
      "reason": "Document appears to be blank or corrupted"
    }
  }
}
```

---

## 3. Invoice Status (Async Polling)

### `GET /v1/ingest/invoice/{trace_id}/status`

Consultar el estado de un procesamiento async.

**Request:**
```http
GET /v1/ingest/invoice/trc_7f8a9b0c/status HTTP/1.1
X-API-Key: pk_live_xxxxxxxxxxxxxxxxxxxx
```

**Response: 200 OK**
```json
{
  "trace_id": "trc_7f8a9b0c-1234-5678-9abc-def012345678",
  "status": "completed",
  "result": { ... },
  "created_at": "2026-01-19T19:30:00Z",
  "completed_at": "2026-01-19T19:30:03Z"
}
```

---

## 4. Human Decision (Webhook/Manual)

### `POST /v1/ingest/invoice/{trace_id}/decision`

Enviar la decisión humana para un invoice en estado `pending_approval`.

**Request:**
```http
POST /v1/ingest/invoice/trc_7f8a9b0c/decision HTTP/1.1
X-API-Key: pk_live_xxxxxxxxxxxxxxxxxxxx
Content-Type: application/json
```

**Request Body:**
```json
{
  "decision": "approve",
  "reason": "Discrepancies within acceptable range per policy",
  "approved_by": "john.doe@client.com"
}
```

| Campo | Tipo | Valores | Descripción |
|-------|------|---------|-------------|
| `decision` | Enum | `approve`, `reject`, `claim` | Decisión tomada |
| `reason` | String | - | Justificación (requerido para reject/claim) |
| `approved_by` | String | - | Identificador del aprobador |

**Response: 200 OK**
```json
{
  "trace_id": "trc_7f8a9b0c-1234-5678-9abc-def012345678",
  "status": "completed",
  "final_action": "human_approved",
  "decision_recorded_at": "2026-01-19T20:15:00Z"
}
```

---

## 5. Admin: Tenant Management

### `POST /v1/admin/tenant`

Crear un nuevo Tenant (cliente). **Requiere API Key con permisos admin.**

**Request:**
```http
POST /v1/admin/tenant HTTP/1.1
X-API-Key: pk_admin_xxxxxxxxxxxxxxxxxxxx
Content-Type: application/json
```

**Request Body:**
```json
{
  "name": "Acme Corporation",
  "slug": "acme-corp",
  "contact_email": "ops@acme.com",
  "config": {
    "erp_type": "sap_b1",
    "erp_base_url": "https://sap.acme.com/b1s/v1",
    "erp_credentials": {
      "company_db": "ACME_PROD",
      "username": "proctor_api",
      "password_encrypted": "enc_xxxxx"
    },
    "thresholds": {
      "discrepancy_percentage": 0.05,
      "auto_approve_limit": 5000.00,
      "critical_threshold": 50000.00
    },
    "notifications": {
      "email_on_approval_required": true,
      "email_recipients": ["purchasing@acme.com"],
      "webhook_url": "https://acme.com/webhooks/proctor"
    }
  }
}
```

**Response: 201 Created**
```json
{
  "tenant_id": "tnt_abc123",
  "name": "Acme Corporation",
  "slug": "acme-corp",
  "api_keys": {
    "live": "pk_live_xxxxxxxxxxxxxxxxxxxx",
    "test": "pk_test_xxxxxxxxxxxxxxxxxxxx"
  },
  "created_at": "2026-01-19T19:30:00Z"
}
```

### `GET /v1/admin/tenant/{tenant_id}`

Obtener configuración de un Tenant.

### `PATCH /v1/admin/tenant/{tenant_id}`

Actualizar configuración de un Tenant.

### `DELETE /v1/admin/tenant/{tenant_id}`

Desactivar un Tenant (soft delete).

---

## Rate Limiting

| Plan | Requests/min | Requests/day | Max File Size |
|------|--------------|--------------|---------------|
| Free | 10 | 100 | 5 MB |
| Pro | 60 | 5,000 | 25 MB |
| Enterprise | 300 | Unlimited | 100 MB |

**Headers de Rate Limit:**
```http
X-RateLimit-Limit: 60
X-RateLimit-Remaining: 45
X-RateLimit-Reset: 1705693800
```

**Response: 429 Too Many Requests**
```json
{
  "error": {
    "code": "RATE_LIMIT_EXCEEDED",
    "message": "Too many requests",
    "retry_after": 35
  }
}
```

---

## Error Codes Reference

| Code | HTTP Status | Descripción |
|------|-------------|-------------|
| `MISSING_API_KEY` | 401 | Header X-API-Key no enviado |
| `INVALID_API_KEY` | 401 | API Key no existe |
| `API_KEY_DISABLED` | 403 | Tenant deshabilitado |
| `INSUFFICIENT_PERMISSIONS` | 403 | Key sin permisos |
| `INVALID_FILE_TYPE` | 400 | Tipo de archivo no soportado |
| `FILE_TOO_LARGE` | 400 | Archivo excede límite |
| `INVALID_JSON` | 400 | JSON malformado |
| `VALIDATION_ERROR` | 422 | Datos no pasan validación |
| `OCR_EXTRACTION_FAILED` | 422 | No se pudo extraer data |
| `ERP_CONNECTION_ERROR` | 502 | Error conectando a ERP del cliente |
| `PROCESSING_TIMEOUT` | 504 | Timeout en procesamiento |
| `RATE_LIMIT_EXCEEDED` | 429 | Límite de requests excedido |
| `INTERNAL_ERROR` | 500 | Error interno del servidor |

---

## Webhook Callbacks

Cuando se proporciona `callback_url`, PROCTOR enviará un POST con el resultado:

```http
POST https://client.com/webhook/proctor HTTP/1.1
Content-Type: application/json
X-Proctor-Signature: sha256=xxxxxxxxxxxx
X-Proctor-Timestamp: 1705693800
```

```json
{
  "event": "invoice.processed",
  "trace_id": "trc_7f8a9b0c-1234-5678-9abc-def012345678",
  "result": { ... },
  "timestamp": "2026-01-19T19:30:03Z"
}
```

**Signature Verification:**
```python
import hmac
import hashlib

def verify_signature(payload: bytes, signature: str, secret: str) -> bool:
    expected = hmac.new(
        secret.encode(),
        payload,
        hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(f"sha256={expected}", signature)
```

---

*Última actualización: 2026-01-19*
