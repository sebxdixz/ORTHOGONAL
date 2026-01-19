-- ============================================
-- Migration 002: Create vendors table
-- ============================================

CREATE TABLE IF NOT EXISTS vendors (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    
    -- Identificación
    vendor_code VARCHAR(50) NOT NULL,
    tax_id VARCHAR(50),
    name VARCHAR(255) NOT NULL,
    legal_name VARCHAR(255),
    
    -- Contacto
    email VARCHAR(255),
    phone VARCHAR(50),
    address TEXT,
    country VARCHAR(3),
    
    -- Configuración
    payment_terms VARCHAR(50) DEFAULT 'NET30',
    currency VARCHAR(3) DEFAULT 'USD',
    
    -- Métricas (calculadas por The Closer)
    total_cases INT DEFAULT 0,
    total_discrepancies INT DEFAULT 0,
    total_amount_processed DECIMAL(15,2) DEFAULT 0,
    average_discrepancy_rate DECIMAL(5,4) DEFAULT 0,
    quality_score DECIMAL(3,2) DEFAULT 5.00,
    
    -- Estado
    is_active BOOLEAN DEFAULT true,
    
    -- Timestamps
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    
    -- Constraints
    CONSTRAINT uq_vendor_tenant_code UNIQUE (tenant_id, vendor_code)
);

-- Índices
CREATE INDEX IF NOT EXISTS idx_vendors_tenant ON vendors(tenant_id);
CREATE INDEX IF NOT EXISTS idx_vendors_tax_id ON vendors(tenant_id, tax_id);
CREATE INDEX IF NOT EXISTS idx_vendors_active ON vendors(tenant_id, is_active);
CREATE INDEX IF NOT EXISTS idx_vendors_name ON vendors(tenant_id, name);

-- Trigger para updated_at
DROP TRIGGER IF EXISTS update_vendors_updated_at ON vendors;
CREATE TRIGGER update_vendors_updated_at
    BEFORE UPDATE ON vendors
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- Insertar vendor demo
INSERT INTO vendors (tenant_id, vendor_code, name, email, tax_id, payment_terms)
SELECT id, 'VENDOR-001', 'Acme Supplies Inc.', 'billing@acme-supplies.com', '12-3456789', 'NET30'
FROM tenants WHERE slug = 'demo-corp'
ON CONFLICT DO NOTHING;

INSERT INTO vendors (tenant_id, vendor_code, name, email, tax_id, payment_terms)
SELECT id, 'VENDOR-002', 'Global Parts Co.', 'accounts@globalparts.com', '98-7654321', 'NET45'
FROM tenants WHERE slug = 'demo-corp'
ON CONFLICT DO NOTHING;
