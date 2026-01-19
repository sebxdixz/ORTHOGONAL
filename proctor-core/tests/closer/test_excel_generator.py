"""Tests for Excel report generator."""

import pytest
from pathlib import Path

from app.services.closer.excel import ExcelGenerator


class TestExcelGenerator:
    """Tests for ExcelGenerator."""
    
    @pytest.fixture
    def generator(self):
        """Create generator instance."""
        return ExcelGenerator()
    
    def test_generate_creates_file(
        self,
        generator,
        sample_cases,
        sample_vendors,
        sample_kpis,
        temp_output_dir,
    ):
        """Test that generate creates an Excel file."""
        # Convert sample_cases to the expected format
        cases = []
        for c in sample_cases:
            cases.append({
                "case_id": str(c["id"])[:8],
                "invoice_number": c["invoice_number"],
                "po_number": c["po_number"],
                "invoice_amount": float(c["invoice_amount"]),
                "po_amount": float(c["po_amount"]),
                "variance": float(c["po_vs_invoice_diff"]),
                "variance_percentage": 0.0,
                "status": c["status"],
                "resolution": c["resolution"],
                "match_score": float(c["match_score"]),
                "created_at": c["created_at"][:10],
                "resolved_at": "",
            })
        
        output_path = temp_output_dir / "test_report.xlsx"
        
        result = generator.generate(
            cases=cases,
            vendors=sample_vendors,
            kpis=sample_kpis,
            discrepancy_analysis={
                "amount_mismatch": {"count": 1, "total_amount": 500.0, "avg_amount": 500.0},
                "quantity_mismatch": {"count": 1, "total_amount": 0.0, "avg_amount": 0.0},
            },
            output_path=output_path,
            tenant_name="Test Corp",
            report_period="January 2026",
            data_hash="abc123def456",
        )
        
        assert result.exists()
        assert result.suffix == ".xlsx"
        assert result.stat().st_size > 0
    
    def test_generate_has_required_sheets(
        self,
        generator,
        sample_cases,
        sample_vendors,
        sample_kpis,
        temp_output_dir,
    ):
        """Test that generated Excel has all required sheets."""
        try:
            from openpyxl import load_workbook
        except ImportError:
            pytest.skip("openpyxl not installed")
        
        cases = [
            {
                "case_id": "abc123",
                "invoice_number": "INV-001",
                "po_number": "PO-001",
                "invoice_amount": 1000.0,
                "po_amount": 1000.0,
                "variance": 0.0,
                "variance_percentage": 0.0,
                "status": "approved",
                "resolution": "auto_approved",
                "match_score": 1.0,
                "created_at": "2026-01-15",
                "resolved_at": "2026-01-15",
            }
        ]
        
        output_path = temp_output_dir / "test_sheets.xlsx"
        
        generator.generate(
            cases=cases,
            vendors=sample_vendors,
            kpis=sample_kpis,
            discrepancy_analysis={},
            output_path=output_path,
            tenant_name="Test Corp",
            report_period="January 2026",
            data_hash="abc123",
        )
        
        wb = load_workbook(output_path)
        sheet_names = wb.sheetnames
        
        assert "Executive Summary" in sheet_names
        assert "All Cases" in sheet_names
        assert "Vendor Scorecard" in sheet_names
        assert "Discrepancy Analysis" in sheet_names
        assert "Metadata" in sheet_names
        
        wb.close()
    
    def test_metadata_sheet_contains_hash(
        self,
        generator,
        sample_kpis,
        temp_output_dir,
    ):
        """Test that Metadata sheet contains the data hash."""
        try:
            from openpyxl import load_workbook
        except ImportError:
            pytest.skip("openpyxl not installed")
        
        output_path = temp_output_dir / "test_metadata.xlsx"
        data_hash = "a1b2c3d4e5f6g7h8i9j0k1l2m3n4o5p6"
        
        generator.generate(
            cases=[],
            vendors=[],
            kpis=sample_kpis,
            discrepancy_analysis={},
            output_path=output_path,
            data_hash=data_hash,
        )
        
        wb = load_workbook(output_path)
        ws = wb["Metadata"]
        
        # Find the hash in the sheet
        found_hash = False
        for row in ws.iter_rows(values_only=True):
            if data_hash in str(row):
                found_hash = True
                break
        
        assert found_hash, "Data hash not found in Metadata sheet"
        
        wb.close()
