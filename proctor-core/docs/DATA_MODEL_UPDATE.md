# PROCTOR Data Model - The Closer Module

> **3-Way Match Persistence & Audit Trail**  
> *Versión: 1.0.0*

---

## Resumen Ejecutivo

Este documento define el modelo de datos para el módulo "The Closer", que centraliza la persistencia de los casos de conciliación (3-Way Match) y habilita la generación de reportes de auditoría mensuales.

### Principios de Diseño

| Principio | Implementación |
|-----------|----------------|
| **No Binarios en DB** | Documentos almacenados en Object Storage (S3/Supabase), solo URLs en DB |
| **Audit Trail** | Timestamps inmutables, hash de integridad, soft deletes |
| **Multi-Tenant** | Todas las tablas tienen `tenant_id` como FK |
| **Query Performance** | Índices en `created_at`, `tenant_id`, `status` para reportes mensuales |

---

## Entity Relationship Diagram

```
┌─────────────────────────────────────────────────────────────────────────┐
│                              TENANTS                                    │
│  (Existente - ver BACKLOG_PLATFORM.md)                                  │
└────────────────────────────────┬────────────────────────────────────────┘
                                 │ 1:N
                                 │
        ┌────────────────────────┼────────────────────────┐
        │                        │                        │
        ▼                        ▼                        ▼
┌───────────────┐      ┌─────────────────┐      ┌─────────────────┐
│   VENDORS     │      │ RECONCILIATION  │      │    STORED       │
│               │◀─────│     CASES       │─────▶│   DOCUMENTS     │
│  vendor_id    │ N:1  │                 │ 1:N  │                 │
│  name         │      │  case_id        │      │  document_id    │
│  tax_id       │      │  tenant_id (FK) │      │  case_id (FK)   │
│  email        │      │  vendor_id (FK) │      │  document_type  │
│  rating       │      │  status         │      │  storage_url    │
└───────────────┘      │  po_number      │      │  file_hash      │
                       │  invoice_number │      │  uploaded_at    │
                       │  grn_number     │      └─────────────────┘
                       │  amounts...     │
                       │  discrepancies  │
                       │  created_at     │
                       └─────────────────┘
                                 │
                                 │ 1:N
                                 ▼
                       ┌─────────────────┐
                       │  CASE_HISTORY   │
                       │                 │
                       │  event_id       │
                       │  case_id (FK)   │
                       │  action         │
                       │  actor          │
                       │  details        │
                       │  created_at     │
                       └─────────────────┘
```

---

## Tabla: `vendors`

Catálogo maestro de proveedores por tenant.

```sql
CREATE TABLE vendors (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    
    -- Identificación
    vendor_code VARCHAR(50) NOT NULL,           -- Código interno (ej: "V001")
    tax_id VARCHAR(50),                          -- RUT/RFC/EIN
    name VARCHAR(255) NOT NULL,
    legal_name VARCHAR(255),
    
    -- Contacto
    email VARCHAR(255),
    phone VARCHAR(50),
    address TEXT,
    country VARCHAR(3),                          -- ISO 3166-1 alpha-3
    
    -- Configuración
    payment_terms VARCHAR(50) DEFAULT 'NET30',   -- NET30, NET45, COD, etc.
    currency VARCHAR(3) DEFAULT 'USD',           -- ISO 4217
    
    -- Métricas (calculadas por The Closer)
    total_cases INT DEFAULT 0,
    total_discrepancies INT DEFAULT 0,
    total_amount_processed DECIMAL(15,2) DEFAULT 0,
    average_discrepancy_rate DECIMAL(5,4) DEFAULT 0,  -- 0.0000 a 1.0000
    quality_score DECIMAL(3,2) DEFAULT 5.00,          -- 0.00 a 5.00
    
    -- Estado
    is_active BOOLEAN DEFAULT true,
    
    -- Timestamps
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    
    -- Constraints
    CONSTRAINT uq_vendor_tenant_code UNIQUE (tenant_id, vendor_code)
);

-- Índices
CREATE INDEX idx_vendors_tenant ON vendors(tenant_id);
CREATE INDEX idx_vendors_tax_id ON vendors(tenant_id, tax_id);
CREATE INDEX idx_vendors_active ON vendors(tenant_id, is_active);
```

---

## Tabla: `reconciliation_cases`

Tabla maestra del 3-Way Match. Un caso representa la conciliación entre:
- **Purchase Order (PO/OC)** — Lo que se pidió
- **Goods Receipt Note (GRN)** — Lo que se recibió
- **Invoice (Factura)** — Lo que se facturó

```sql
CREATE TABLE reconciliation_cases (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    vendor_id UUID REFERENCES vendors(id) ON DELETE SET NULL,
    
    -- Identificadores de Documentos
    po_number VARCHAR(100),                      -- Número de Orden de Compra
    grn_number VARCHAR(100),                     -- Número de Recepción (Goods Receipt)
    invoice_number VARCHAR(100) NOT NULL,        -- Número de Factura
    
    -- Estado del Caso
    status VARCHAR(50) NOT NULL DEFAULT 'pending',
    -- Valores: pending, processing, matched, discrepancy_found, 
    --          pending_approval, approved, rejected, claimed, closed
    
    -- Fechas de Documentos
    po_date DATE,
    grn_date DATE,
    invoice_date DATE,
    due_date DATE,
    
    -- Montos (en moneda original)
    currency VARCHAR(3) DEFAULT 'USD',
    po_amount DECIMAL(15,2),                     -- Total de la OC
    grn_amount DECIMAL(15,2),                    -- Total recibido (valorizado)
    invoice_amount DECIMAL(15,2) NOT NULL,       -- Total facturado
    
    -- Diferencias Calculadas
    po_vs_invoice_diff DECIMAL(15,2),            -- invoice_amount - po_amount
    grn_vs_invoice_diff DECIMAL(15,2),           -- invoice_amount - grn_amount
    
    -- Match Quality
    match_score DECIMAL(5,4) DEFAULT 0,          -- 0.0000 a 1.0000 (1 = perfect match)
    confidence_score DECIMAL(5,4) DEFAULT 0,     -- Score del agente PROCTOR
    
    -- Discrepancias (JSONB para flexibilidad)
    discrepancies JSONB DEFAULT '[]',
    /*
    Ejemplo:
    [
        {
            "type": "quantity_mismatch",
            "severity": "medium",
            "field": "line_items[0].quantity",
            "expected": "100",
            "actual": "110",
            "difference": 10,
            "difference_percentage": 10.0
        }
    ]
    */
    
    -- Resolución
    resolution VARCHAR(50),
    -- Valores: auto_approved, human_approved, rejected, claim_sent, written_off
    resolution_notes TEXT,
    resolved_by VARCHAR(255),                    -- Email o ID del aprobador
    resolved_at TIMESTAMPTZ,
    
    -- Claim (si aplica)
    claim_sent_at TIMESTAMPTZ,
    claim_response TEXT,
    claim_resolved_at TIMESTAMPTZ,
    
    -- Trazabilidad del Agente
    trace_id VARCHAR(100) NOT NULL,              -- PROCTOR trace_id
    agent_version VARCHAR(20) DEFAULT '1.0.0',
    processing_time_ms INT,
    
    -- Periodo Contable (para reportes)
    fiscal_year INT GENERATED ALWAYS AS (EXTRACT(YEAR FROM invoice_date)) STORED,
    fiscal_month INT GENERATED ALWAYS AS (EXTRACT(MONTH FROM invoice_date)) STORED,
    
    -- Timestamps
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    closed_at TIMESTAMPTZ,
    
    -- Soft Delete
    is_deleted BOOLEAN DEFAULT false,
    deleted_at TIMESTAMPTZ
);

-- ==================== ÍNDICES CRÍTICOS ====================

-- Para queries por tenant (siempre filtrar por tenant primero)
CREATE INDEX idx_cases_tenant ON reconciliation_cases(tenant_id);

-- Para reportes mensuales (filtro por rango de fechas)
CREATE INDEX idx_cases_tenant_created ON reconciliation_cases(tenant_id, created_at DESC);
CREATE INDEX idx_cases_fiscal_period ON reconciliation_cases(tenant_id, fiscal_year, fiscal_month);

-- Para búsqueda por estado
CREATE INDEX idx_cases_tenant_status ON reconciliation_cases(tenant_id, status);

-- Para búsqueda por vendor
CREATE INDEX idx_cases_vendor ON reconciliation_cases(vendor_id);

-- Para lookup por trace_id (debugging)
CREATE INDEX idx_cases_trace ON reconciliation_cases(trace_id);

-- Para lookup por número de documento
CREATE INDEX idx_cases_invoice ON reconciliation_cases(tenant_id, invoice_number);
CREATE INDEX idx_cases_po ON reconciliation_cases(tenant_id, po_number);

-- Filtro de activos (excluir soft-deleted)
CREATE INDEX idx_cases_active ON reconciliation_cases(tenant_id, is_deleted) 
    WHERE is_deleted = false;

-- ==================== TRIGGER: updated_at ====================
CREATE TRIGGER update_reconciliation_cases_updated_at
    BEFORE UPDATE ON reconciliation_cases
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();
```

---

## Tabla: `stored_documents`

Registro de documentos almacenados en Object Storage. **NO almacena binarios**, solo metadatos y URLs.

```sql
CREATE TABLE stored_documents (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    case_id UUID REFERENCES reconciliation_cases(id) ON DELETE CASCADE,
    
    -- Tipo de Documento
    document_type VARCHAR(50) NOT NULL,
    -- Valores: purchase_order, goods_receipt, invoice, claim, supporting_doc
    
    -- Referencia al Storage
    storage_provider VARCHAR(50) DEFAULT 'supabase',  -- supabase, s3, gcs, azure
    storage_bucket VARCHAR(100) NOT NULL,
    storage_path VARCHAR(500) NOT NULL,               -- Path dentro del bucket
    storage_url TEXT NOT NULL,                        -- URL pública o firmada
    
    -- URL Firmada (si aplica)
    signed_url TEXT,
    signed_url_expires_at TIMESTAMPTZ,
    
    -- Metadatos del Archivo
    original_filename VARCHAR(255),
    mime_type VARCHAR(100),
    file_size_bytes BIGINT,
    
    -- Integridad
    file_hash_sha256 VARCHAR(64) NOT NULL,            -- Hash del archivo original
    
    -- OCR/Extracción
    extracted_data JSONB,                             -- Datos extraídos por OCR
    extraction_confidence DECIMAL(5,4),
    
    -- Timestamps
    uploaded_at TIMESTAMPTZ DEFAULT NOW(),
    last_accessed_at TIMESTAMPTZ,
    
    -- Soft Delete (retención de documentos)
    is_deleted BOOLEAN DEFAULT false,
    deleted_at TIMESTAMPTZ,
    retention_until TIMESTAMPTZ                       -- Fecha hasta la cual retener
);

-- Índices
CREATE INDEX idx_docs_tenant ON stored_documents(tenant_id);
CREATE INDEX idx_docs_case ON stored_documents(case_id);
CREATE INDEX idx_docs_type ON stored_documents(tenant_id, document_type);
CREATE INDEX idx_docs_hash ON stored_documents(file_hash_sha256);
```

---

## Tabla: `case_history`

Audit trail de todas las acciones sobre un caso.

```sql
CREATE TABLE case_history (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    case_id UUID NOT NULL REFERENCES reconciliation_cases(id) ON DELETE CASCADE,
    
    -- Acción
    action VARCHAR(100) NOT NULL,
    -- Valores: created, status_changed, document_uploaded, document_removed,
    --          discrepancy_detected, human_review_requested, approved, rejected,
    --          claim_sent, claim_resolved, note_added, closed
    
    -- Actor
    actor_type VARCHAR(50) NOT NULL,              -- system, agent, user, webhook
    actor_id VARCHAR(255),                        -- Email, service name, etc.
    
    -- Detalles
    previous_value JSONB,                         -- Estado anterior (si aplica)
    new_value JSONB,                              -- Estado nuevo (si aplica)
    notes TEXT,
    
    -- Contexto
    ip_address VARCHAR(45),
    user_agent TEXT,
    
    -- Timestamp inmutable
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Índices
CREATE INDEX idx_history_case ON case_history(case_id);
CREATE INDEX idx_history_case_created ON case_history(case_id, created_at DESC);
CREATE INDEX idx_history_action ON case_history(action);
```

---

## Tabla: `monthly_reports`

Registro de reportes generados para audit trail.

```sql
CREATE TABLE monthly_reports (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    
    -- Periodo
    report_year INT NOT NULL,
    report_month INT NOT NULL,                    -- 1-12
    
    -- Tipo
    report_type VARCHAR(50) NOT NULL,             -- monthly_close, quarterly, annual
    
    -- Archivos Generados
    pdf_storage_url TEXT,
    pdf_file_hash VARCHAR(64),                    -- SHA-256 del PDF
    excel_storage_url TEXT,
    excel_file_hash VARCHAR(64),
    
    -- KPIs del Periodo
    total_cases INT,
    total_matched INT,
    total_discrepancies INT,
    total_amount_processed DECIMAL(15,2),
    total_discrepancy_amount DECIMAL(15,2),
    average_match_score DECIMAL(5,4),
    
    -- Generación
    generated_at TIMESTAMPTZ DEFAULT NOW(),
    generated_by VARCHAR(255),                    -- 'system/monthly_cron' o user
    generation_time_ms INT,
    
    -- Distribución
    distributed_at TIMESTAMPTZ,
    distribution_list TEXT[],                     -- Array de emails
    distribution_status VARCHAR(50),              -- pending, sent, failed
    
    -- Constraints
    CONSTRAINT uq_monthly_report UNIQUE (tenant_id, report_year, report_month, report_type)
);

-- Índices
CREATE INDEX idx_reports_tenant ON monthly_reports(tenant_id);
CREATE INDEX idx_reports_period ON monthly_reports(tenant_id, report_year, report_month);
```

---

## Views para Reportes

### Vista: Resumen Mensual por Vendor

```sql
CREATE OR REPLACE VIEW v_vendor_monthly_summary AS
SELECT 
    rc.tenant_id,
    rc.vendor_id,
    v.vendor_code,
    v.name AS vendor_name,
    rc.fiscal_year,
    rc.fiscal_month,
    COUNT(*) AS total_cases,
    COUNT(*) FILTER (WHERE rc.status = 'matched' OR rc.resolution = 'auto_approved') AS matched_cases,
    COUNT(*) FILTER (WHERE rc.status = 'discrepancy_found') AS discrepancy_cases,
    SUM(rc.invoice_amount) AS total_invoiced,
    SUM(ABS(COALESCE(rc.po_vs_invoice_diff, 0))) AS total_po_variance,
    AVG(rc.match_score) AS avg_match_score,
    AVG(rc.confidence_score) AS avg_confidence
FROM reconciliation_cases rc
LEFT JOIN vendors v ON rc.vendor_id = v.id
WHERE rc.is_deleted = false
GROUP BY rc.tenant_id, rc.vendor_id, v.vendor_code, v.name, rc.fiscal_year, rc.fiscal_month;
```

### Vista: KPIs Mensuales del Tenant

```sql
CREATE OR REPLACE VIEW v_tenant_monthly_kpis AS
SELECT 
    tenant_id,
    fiscal_year,
    fiscal_month,
    COUNT(*) AS total_cases,
    COUNT(*) FILTER (WHERE resolution = 'auto_approved') AS auto_approved,
    COUNT(*) FILTER (WHERE resolution = 'human_approved') AS human_approved,
    COUNT(*) FILTER (WHERE resolution = 'rejected') AS rejected,
    COUNT(*) FILTER (WHERE resolution = 'claim_sent') AS claims_sent,
    SUM(invoice_amount) AS total_invoiced,
    SUM(ABS(COALESCE(po_vs_invoice_diff, 0))) AS total_variance,
    AVG(match_score) AS avg_match_score,
    AVG(processing_time_ms) AS avg_processing_time_ms,
    COUNT(DISTINCT vendor_id) AS unique_vendors
FROM reconciliation_cases
WHERE is_deleted = false
GROUP BY tenant_id, fiscal_year, fiscal_month;
```

---

## Storage Path Convention

```
{tenant_slug}/
├── documents/
│   ├── invoices/
│   │   └── {year}/{month}/{invoice_number}_{hash}.pdf
│   ├── purchase_orders/
│   │   └── {year}/{month}/{po_number}_{hash}.pdf
│   └── goods_receipts/
│       └── {year}/{month}/{grn_number}_{hash}.pdf
└── reports/
    └── {year}/{month}/
        ├── monthly_close_{year}_{month}.pdf
        └── monthly_close_{year}_{month}.xlsx
```

**Ejemplo:**
```
acme-corp/
├── documents/
│   ├── invoices/
│   │   └── 2026/01/INV-2026001_a1b2c3d4.pdf
│   ├── purchase_orders/
│   │   └── 2026/01/PO-2026001_e5f6g7h8.pdf
└── reports/
    └── 2026/01/
        ├── monthly_close_2026_01.pdf
        └── monthly_close_2026_01.xlsx
```

---

## Migración Inicial

```sql
-- Ejecutar después de init-db.sql existente

-- 1. Crear función si no existe
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ language 'plpgsql';

-- 2. Ejecutar scripts de creación de tablas en orden:
--    a) vendors
--    b) reconciliation_cases
--    c) stored_documents
--    d) case_history
--    e) monthly_reports

-- 3. Crear views

-- 4. Insertar vendor demo
INSERT INTO vendors (tenant_id, vendor_code, name, email, tax_id)
SELECT id, 'VENDOR-001', 'Acme Supplies Inc.', 'billing@acme-supplies.com', '12-3456789'
FROM tenants WHERE slug = 'demo-corp'
ON CONFLICT DO NOTHING;
```

---

*Última actualización: 2026-01-19*
