-- ============================================
-- Migration 007: Create reporting views
-- ============================================

-- ==================== Vista: Resumen Mensual por Vendor ====================
CREATE OR REPLACE VIEW v_vendor_monthly_summary AS
SELECT 
    rc.tenant_id,
    rc.vendor_id,
    v.vendor_code,
    v.name AS vendor_name,
    rc.fiscal_year,
    rc.fiscal_month,
    COUNT(*) AS total_cases,
    COUNT(*) FILTER (WHERE rc.status IN ('matched', 'approved', 'closed') OR rc.resolution = 'auto_approved') AS matched_cases,
    COUNT(*) FILTER (WHERE rc.status = 'discrepancy_found' OR jsonb_array_length(rc.discrepancies) > 0) AS discrepancy_cases,
    COALESCE(SUM(rc.invoice_amount), 0) AS total_invoiced,
    COALESCE(SUM(ABS(rc.po_vs_invoice_diff)), 0) AS total_po_variance,
    COALESCE(AVG(rc.match_score), 0) AS avg_match_score,
    COALESCE(AVG(rc.confidence_score), 0) AS avg_confidence
FROM reconciliation_cases rc
LEFT JOIN vendors v ON rc.vendor_id = v.id
WHERE rc.is_deleted = false
GROUP BY rc.tenant_id, rc.vendor_id, v.vendor_code, v.name, rc.fiscal_year, rc.fiscal_month;

-- ==================== Vista: KPIs Mensuales del Tenant ====================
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
    COUNT(*) FILTER (WHERE status IN ('matched', 'approved', 'closed')) AS total_matched,
    COUNT(*) FILTER (WHERE jsonb_array_length(discrepancies) > 0) AS with_discrepancies,
    COALESCE(SUM(invoice_amount), 0) AS total_invoiced,
    COALESCE(SUM(ABS(po_vs_invoice_diff)), 0) AS total_variance,
    COALESCE(AVG(match_score), 0) AS avg_match_score,
    COALESCE(AVG(processing_time_ms), 0) AS avg_processing_time_ms,
    COUNT(DISTINCT vendor_id) AS unique_vendors,
    MIN(created_at) AS period_start,
    MAX(created_at) AS period_end
FROM reconciliation_cases
WHERE is_deleted = false
GROUP BY tenant_id, fiscal_year, fiscal_month;

-- ==================== Vista: Análisis de Discrepancias ====================
CREATE OR REPLACE VIEW v_discrepancy_analysis AS
WITH discrepancy_items AS (
    SELECT 
        rc.tenant_id,
        rc.fiscal_year,
        rc.fiscal_month,
        rc.id AS case_id,
        rc.invoice_amount,
        d->>'type' AS discrepancy_type,
        d->>'severity' AS severity,
        (d->>'difference')::numeric AS difference_amount
    FROM reconciliation_cases rc,
    jsonb_array_elements(rc.discrepancies) AS d
    WHERE rc.is_deleted = false
      AND jsonb_array_length(rc.discrepancies) > 0
)
SELECT 
    tenant_id,
    fiscal_year,
    fiscal_month,
    discrepancy_type,
    severity,
    COUNT(*) AS occurrence_count,
    COUNT(DISTINCT case_id) AS affected_cases,
    COALESCE(SUM(ABS(difference_amount)), 0) AS total_difference,
    COALESCE(AVG(ABS(difference_amount)), 0) AS avg_difference
FROM discrepancy_items
GROUP BY tenant_id, fiscal_year, fiscal_month, discrepancy_type, severity;

-- ==================== Vista: Top Vendors por Volumen ====================
CREATE OR REPLACE VIEW v_top_vendors AS
SELECT 
    tenant_id,
    vendor_id,
    vendor_code,
    name AS vendor_name,
    total_cases,
    total_discrepancies,
    total_amount_processed,
    average_discrepancy_rate,
    quality_score,
    CASE 
        WHEN quality_score >= 4.5 THEN 'A'
        WHEN quality_score >= 3.5 THEN 'B'
        WHEN quality_score >= 2.5 THEN 'C'
        WHEN quality_score >= 1.5 THEN 'D'
        ELSE 'F'
    END AS quality_grade
FROM vendors
WHERE is_active = true
ORDER BY total_amount_processed DESC;
