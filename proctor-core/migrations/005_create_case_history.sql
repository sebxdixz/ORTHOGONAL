-- ============================================
-- Migration 005: Create case_history table
-- ============================================

CREATE TABLE IF NOT EXISTS case_history (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    case_id UUID NOT NULL REFERENCES reconciliation_cases(id) ON DELETE CASCADE,
    
    -- Acción
    action VARCHAR(100) NOT NULL,
    -- Valores: created, status_changed, document_uploaded, document_removed,
    --          discrepancy_detected, human_review_requested, approved, rejected,
    --          claim_sent, claim_resolved, note_added, closed, reopened
    
    -- Actor
    actor_type VARCHAR(50) NOT NULL,
    actor_id VARCHAR(255),
    
    -- Detalles
    previous_value JSONB,
    new_value JSONB,
    notes TEXT,
    
    -- Contexto
    ip_address VARCHAR(45),
    user_agent TEXT,
    
    -- Timestamp inmutable (sin trigger de update)
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Índices
CREATE INDEX IF NOT EXISTS idx_history_case ON case_history(case_id);
CREATE INDEX IF NOT EXISTS idx_history_case_created ON case_history(case_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_history_action ON case_history(action);
CREATE INDEX IF NOT EXISTS idx_history_actor ON case_history(actor_type, actor_id);
