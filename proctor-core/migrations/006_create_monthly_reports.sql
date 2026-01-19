-- ============================================
-- Migration 006: Create monthly_reports table
-- ============================================

CREATE TABLE IF NOT EXISTS monthly_reports (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    
    -- Periodo
    report_year INT NOT NULL,
    report_month INT NOT NULL,
    
    -- Tipo
    report_type VARCHAR(50) NOT NULL DEFAULT 'monthly_close',
    
    -- Archivos Generados
    pdf_storage_url TEXT,
    pdf_file_hash VARCHAR(64),
    excel_storage_url TEXT,
    excel_file_hash VARCHAR(64),
    
    -- KPIs del Periodo
    total_cases INT DEFAULT 0,
    total_matched INT DEFAULT 0,
    total_discrepancies INT DEFAULT 0,
    total_amount_processed DECIMAL(15,2) DEFAULT 0,
    total_discrepancy_amount DECIMAL(15,2) DEFAULT 0,
    average_match_score DECIMAL(5,4) DEFAULT 0,
    
    -- Datos Hash (para verificar integridad)
    data_hash VARCHAR(64),
    
    -- Generación
    generated_at TIMESTAMPTZ DEFAULT NOW(),
    generated_by VARCHAR(255) DEFAULT 'system/monthly_cron',
    generation_time_ms INT,
    
    -- Distribución
    distributed_at TIMESTAMPTZ,
    distribution_list TEXT[],
    distribution_status VARCHAR(50) DEFAULT 'pending',
    distribution_error TEXT,
    
    -- Constraints
    CONSTRAINT uq_monthly_report UNIQUE (tenant_id, report_year, report_month, report_type)
);

-- Índices
CREATE INDEX IF NOT EXISTS idx_reports_tenant ON monthly_reports(tenant_id);
CREATE INDEX IF NOT EXISTS idx_reports_period ON monthly_reports(tenant_id, report_year, report_month);
CREATE INDEX IF NOT EXISTS idx_reports_status ON monthly_reports(distribution_status);
