-- ============================================
-- Migration 003: Create reconciliation_cases table
-- ============================================

CREATE TABLE IF NOT EXISTS reconciliation_cases (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    vendor_id UUID REFERENCES vendors(id) ON DELETE SET NULL,
    
    -- Identificadores de Documentos
    po_number VARCHAR(100),
    grn_number VARCHAR(100),
    invoice_number VARCHAR(100) NOT NULL,
    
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
    po_amount DECIMAL(15,2),
    grn_amount DECIMAL(15,2),
    invoice_amount DECIMAL(15,2) NOT NULL,
    
    -- Diferencias Calculadas
    po_vs_invoice_diff DECIMAL(15,2),
    grn_vs_invoice_diff DECIMAL(15,2),
    
    -- Match Quality
    match_score DECIMAL(5,4) DEFAULT 0,
    confidence_score DECIMAL(5,4) DEFAULT 0,
    
    -- Discrepancias (JSONB)
    discrepancies JSONB DEFAULT '[]',
    
    -- Resolución
    resolution VARCHAR(50),
    resolution_notes TEXT,
    resolved_by VARCHAR(255),
    resolved_at TIMESTAMPTZ,
    
    -- Claim
    claim_sent_at TIMESTAMPTZ,
    claim_response TEXT,
    claim_resolved_at TIMESTAMPTZ,
    
    -- Trazabilidad del Agente
    trace_id VARCHAR(100) NOT NULL,
    agent_version VARCHAR(20) DEFAULT '1.0.0',
    processing_time_ms INT,
    
    -- Periodo Contable (columnas generadas)
    fiscal_year INT GENERATED ALWAYS AS (EXTRACT(YEAR FROM COALESCE(invoice_date, created_at::date))) STORED,
    fiscal_month INT GENERATED ALWAYS AS (EXTRACT(MONTH FROM COALESCE(invoice_date, created_at::date))) STORED,
    
    -- Timestamps
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    closed_at TIMESTAMPTZ,
    
    -- Soft Delete
    is_deleted BOOLEAN DEFAULT false,
    deleted_at TIMESTAMPTZ
);

-- ==================== ÍNDICES CRÍTICOS ====================

-- Para queries por tenant
CREATE INDEX IF NOT EXISTS idx_cases_tenant ON reconciliation_cases(tenant_id);

-- Para reportes mensuales (filtro por rango de fechas)
CREATE INDEX IF NOT EXISTS idx_cases_tenant_created ON reconciliation_cases(tenant_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_cases_fiscal_period ON reconciliation_cases(tenant_id, fiscal_year, fiscal_month);

-- Para búsqueda por estado
CREATE INDEX IF NOT EXISTS idx_cases_tenant_status ON reconciliation_cases(tenant_id, status);

-- Para búsqueda por vendor
CREATE INDEX IF NOT EXISTS idx_cases_vendor ON reconciliation_cases(vendor_id);

-- Para lookup por trace_id
CREATE INDEX IF NOT EXISTS idx_cases_trace ON reconciliation_cases(trace_id);

-- Para lookup por número de documento
CREATE INDEX IF NOT EXISTS idx_cases_invoice ON reconciliation_cases(tenant_id, invoice_number);
CREATE INDEX IF NOT EXISTS idx_cases_po ON reconciliation_cases(tenant_id, po_number);

-- Filtro de activos
CREATE INDEX IF NOT EXISTS idx_cases_active ON reconciliation_cases(tenant_id, is_deleted) 
    WHERE is_deleted = false;

-- Trigger para updated_at
DROP TRIGGER IF EXISTS update_reconciliation_cases_updated_at ON reconciliation_cases;
CREATE TRIGGER update_reconciliation_cases_updated_at
    BEFORE UPDATE ON reconciliation_cases
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();
