-- ============================================
-- PROCTOR Database Initialization
-- ============================================

-- Enable UUID extension
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- ==================== TENANTS TABLE ====================
CREATE TABLE IF NOT EXISTS tenants (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name VARCHAR(255) NOT NULL,
    slug VARCHAR(100) UNIQUE NOT NULL,
    contact_email VARCHAR(255),
    api_key_live_hash VARCHAR(64) UNIQUE NOT NULL,
    api_key_test_hash VARCHAR(64) UNIQUE,
    config JSONB NOT NULL DEFAULT '{}',
    is_active BOOLEAN DEFAULT true,
    plan VARCHAR(50) DEFAULT 'pro',
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Indexes for fast lookups
CREATE INDEX IF NOT EXISTS idx_tenants_api_key_live ON tenants(api_key_live_hash);
CREATE INDEX IF NOT EXISTS idx_tenants_api_key_test ON tenants(api_key_test_hash);
CREATE INDEX IF NOT EXISTS idx_tenants_slug ON tenants(slug);
CREATE INDEX IF NOT EXISTS idx_tenants_is_active ON tenants(is_active);

-- ==================== PROCESSING TRACES TABLE ====================
CREATE TABLE IF NOT EXISTS processing_traces (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    trace_id VARCHAR(100) UNIQUE NOT NULL,
    tenant_id UUID REFERENCES tenants(id),
    status VARCHAR(50) NOT NULL DEFAULT 'pending',
    invoice_number VARCHAR(100),
    po_reference VARCHAR(100),
    result JSONB,
    discrepancies JSONB DEFAULT '[]',
    decision VARCHAR(50),
    decided_by VARCHAR(255),
    decided_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    completed_at TIMESTAMPTZ
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_traces_tenant_id ON processing_traces(tenant_id);
CREATE INDEX IF NOT EXISTS idx_traces_status ON processing_traces(status);
CREATE INDEX IF NOT EXISTS idx_traces_created_at ON processing_traces(created_at);

-- ==================== AUDIT LOG TABLE ====================
CREATE TABLE IF NOT EXISTS audit_log (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID REFERENCES tenants(id),
    trace_id VARCHAR(100),
    action VARCHAR(100) NOT NULL,
    actor VARCHAR(255),
    details JSONB,
    ip_address VARCHAR(45),
    user_agent TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Index
CREATE INDEX IF NOT EXISTS idx_audit_tenant_id ON audit_log(tenant_id);
CREATE INDEX IF NOT EXISTS idx_audit_created_at ON audit_log(created_at);

-- ==================== UPDATED_AT TRIGGER ====================
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ language 'plpgsql';

CREATE TRIGGER update_tenants_updated_at
    BEFORE UPDATE ON tenants
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- ==================== INSERT DEMO TENANT ====================
INSERT INTO tenants (name, slug, contact_email, api_key_live_hash, api_key_test_hash, config, plan)
VALUES (
    'Demo Corporation',
    'demo-corp',
    'demo@example.com',
    -- Hash of 'pk_live_demo_tenant_key_12345'
    'a1b2c3d4e5f6g7h8i9j0k1l2m3n4o5p6q7r8s9t0u1v2w3x4y5z6a7b8c9d0e1f2',
    -- Hash of 'pk_test_demo_tenant_key_12345'
    'f1e2d3c4b5a6z7y8x9w0v1u2t3s4r5q6p7o8n9m0l1k2j3i4h5g6f7e8d9c0b1a2',
    '{
        "erp": {
            "erp_type": "mock",
            "base_url": "https://mock.erp.local",
            "credentials": {},
            "timeout_seconds": 30
        },
        "thresholds": {
            "discrepancy_percentage": 0.05,
            "auto_approve_limit": "5000.00",
            "critical_threshold": "50000.00"
        },
        "notifications": {
            "email_on_approval_required": true,
            "email_recipients": ["demo@example.com"]
        },
        "features": {
            "human_in_the_loop": true,
            "ocr_enhanced": true
        }
    }',
    'pro'
) ON CONFLICT (slug) DO NOTHING;

-- ==================== GRANT PERMISSIONS ====================
-- (Adjust as needed for your deployment)
-- GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO proctor_api;
-- GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO proctor_api;
