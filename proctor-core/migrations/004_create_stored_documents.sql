-- ============================================
-- Migration 004: Create stored_documents table
-- ============================================

CREATE TABLE IF NOT EXISTS stored_documents (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    case_id UUID REFERENCES reconciliation_cases(id) ON DELETE CASCADE,
    
    -- Tipo de Documento
    document_type VARCHAR(50) NOT NULL,
    -- Valores: purchase_order, goods_receipt, invoice, claim, supporting_doc, report_pdf, report_excel
    
    -- Referencia al Storage
    storage_provider VARCHAR(50) DEFAULT 'supabase',
    storage_bucket VARCHAR(100) NOT NULL,
    storage_path VARCHAR(500) NOT NULL,
    storage_url TEXT NOT NULL,
    
    -- URL Firmada
    signed_url TEXT,
    signed_url_expires_at TIMESTAMPTZ,
    
    -- Metadatos del Archivo
    original_filename VARCHAR(255),
    mime_type VARCHAR(100),
    file_size_bytes BIGINT,
    
    -- Integridad
    file_hash_sha256 VARCHAR(64) NOT NULL,
    
    -- OCR/Extracción
    extracted_data JSONB,
    extraction_confidence DECIMAL(5,4),
    
    -- Timestamps
    uploaded_at TIMESTAMPTZ DEFAULT NOW(),
    last_accessed_at TIMESTAMPTZ,
    
    -- Soft Delete
    is_deleted BOOLEAN DEFAULT false,
    deleted_at TIMESTAMPTZ,
    retention_until TIMESTAMPTZ
);

-- Índices
CREATE INDEX IF NOT EXISTS idx_docs_tenant ON stored_documents(tenant_id);
CREATE INDEX IF NOT EXISTS idx_docs_case ON stored_documents(case_id);
CREATE INDEX IF NOT EXISTS idx_docs_type ON stored_documents(tenant_id, document_type);
CREATE INDEX IF NOT EXISTS idx_docs_hash ON stored_documents(file_hash_sha256);
CREATE INDEX IF NOT EXISTS idx_docs_uploaded ON stored_documents(tenant_id, uploaded_at DESC);
