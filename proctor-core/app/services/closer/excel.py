"""Excel report generator."""

from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

import structlog


logger = structlog.get_logger(__name__)


class ExcelGenerator:
    """
    Generates Excel reports with multiple sheets.
    
    Sheets:
    1. Executive Summary
    2. All Cases (with hyperlinks)
    3. Vendor Scorecard
    4. Discrepancy Analysis
    5. Metadata (audit info)
    """
    
    BRAND_COLOR = "1A1A2E"
    ACCENT_COLOR = "4A90D9"
    HEADER_FONT_COLOR = "FFFFFF"
    
    def generate(
        self,
        cases: list[dict],
        vendors: list[dict],
        kpis: dict,
        discrepancy_analysis: dict,
        document_urls: dict[str, dict] | None = None,
        output_path: Path | str = None,
        agent_version: str = "1.0.0",
        tenant_name: str = "Unknown",
        report_period: str = "",
        data_hash: str = "",
    ) -> Path:
        """
        Generate complete Excel report.
        
        Args:
            cases: List of case dicts
            vendors: List of vendor summary dicts
            kpis: KPI metrics dict
            discrepancy_analysis: Discrepancy breakdown
            document_urls: Optional URLs for documents
            output_path: Output file path
            agent_version: PROCTOR version
            tenant_name: Tenant name for header
            report_period: Period string (e.g., "January 2026")
            data_hash: SHA-256 hash for audit
            
        Returns:
            Path to generated file
        """
        try:
            from openpyxl import Workbook
            from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
            from openpyxl.utils import get_column_letter
        except ImportError:
            raise ImportError("openpyxl required: pip install openpyxl")
        
        if output_path is None:
            output_path = Path(f"report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx")
        output_path = Path(output_path)
        
        logger.info("generating_excel", output_path=str(output_path))
        
        wb = Workbook()
        
        # Styles
        header_fill = PatternFill("solid", fgColor=self.BRAND_COLOR)
        header_font = Font(bold=True, color=self.HEADER_FONT_COLOR)
        accent_font = Font(color=self.ACCENT_COLOR, underline="single")
        bold_font = Font(bold=True)
        thin_border = Border(
            bottom=Side(style='thin', color='E0E0E0')
        )
        
        # Sheet 1: Executive Summary
        ws_summary = wb.active
        ws_summary.title = "Executive Summary"
        self._create_summary_sheet(ws_summary, kpis, tenant_name, report_period, header_fill, header_font)
        
        # Sheet 2: All Cases
        ws_cases = wb.create_sheet("All Cases")
        self._create_cases_sheet(ws_cases, cases, document_urls, header_fill, header_font, accent_font)
        
        # Sheet 3: Vendor Scorecard
        ws_vendors = wb.create_sheet("Vendor Scorecard")
        self._create_vendors_sheet(ws_vendors, vendors, header_fill, header_font)
        
        # Sheet 4: Discrepancy Analysis
        ws_disc = wb.create_sheet("Discrepancy Analysis")
        self._create_discrepancy_sheet(ws_disc, discrepancy_analysis, header_fill, header_font)
        
        # Sheet 5: Metadata
        ws_meta = wb.create_sheet("Metadata")
        self._create_metadata_sheet(ws_meta, kpis, agent_version, data_hash, bold_font)
        
        # Save
        wb.save(output_path)
        
        logger.info("excel_generated", path=str(output_path))
        
        return output_path
    
    def _create_summary_sheet(self, ws, kpis, tenant_name, report_period, header_fill, header_font):
        """Create executive summary sheet."""
        from openpyxl.styles import Font, Alignment
        
        # Title
        ws.merge_cells('A1:D1')
        ws['A1'] = f"PROCTOR Monthly Report - {tenant_name}"
        ws['A1'].font = Font(size=16, bold=True)
        
        ws.merge_cells('A2:D2')
        ws['A2'] = report_period
        ws['A2'].font = Font(size=12)
        
        # KPIs
        ws['A4'] = "Key Performance Indicators"
        ws['A4'].font = Font(size=12, bold=True)
        
        kpi_data = [
            ("Total Cases", kpis.get("total_cases", 0)),
            ("Match Rate", f"{kpis.get('match_rate', 0):.1f}%"),
            ("Total Invoiced", f"${kpis.get('total_invoiced', 0):,.2f}"),
            ("Total Variance", f"${kpis.get('total_variance', 0):,.2f}"),
            ("Variance Rate", f"{kpis.get('variance_rate', 0):.2f}%"),
            ("", ""),
            ("Resolution Breakdown", ""),
            ("Auto-Approved", f"{kpis.get('auto_approved', 0)} ({kpis.get('auto_approval_rate', 0):.1f}%)"),
            ("Human-Approved", kpis.get("human_approved", 0)),
            ("Rejected", kpis.get("rejected", 0)),
            ("Claims Sent", kpis.get("claims_sent", 0)),
            ("", ""),
            ("Performance", ""),
            ("Unique Vendors", kpis.get("unique_vendors", 0)),
            ("Avg Processing Time", f"{kpis.get('avg_processing_time_ms', 0):.0f} ms"),
            ("Avg Match Score", f"{kpis.get('avg_match_score', 0):.2%}"),
        ]
        
        for i, (label, value) in enumerate(kpi_data, start=5):
            ws.cell(row=i, column=1, value=label)
            ws.cell(row=i, column=2, value=value)
            if label and not value:
                ws.cell(row=i, column=1).font = Font(bold=True)
        
        # Adjust column widths
        ws.column_dimensions['A'].width = 25
        ws.column_dimensions['B'].width = 20
    
    def _create_cases_sheet(self, ws, cases, document_urls, header_fill, header_font, accent_font):
        """Create cases sheet with hyperlinks."""
        headers = [
            "Case ID", "Invoice #", "PO #", "Vendor",
            "Invoice Amt", "PO Amt", "Variance", "Var %",
            "Status", "Resolution", "Score",
            "Invoice Doc", "PO Doc",
            "Created", "Resolved"
        ]
        
        # Headers
        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col, value=header)
            cell.fill = header_fill
            cell.font = header_font
        
        # Data
        for row_idx, case in enumerate(cases, start=2):
            ws.cell(row=row_idx, column=1, value=case.get("case_id", ""))
            ws.cell(row=row_idx, column=2, value=case.get("invoice_number", ""))
            ws.cell(row=row_idx, column=3, value=case.get("po_number", ""))
            ws.cell(row=row_idx, column=4, value=case.get("vendor_name", case.get("vendor_id", "")[:8] if case.get("vendor_id") else ""))
            ws.cell(row=row_idx, column=5, value=case.get("invoice_amount", 0))
            ws.cell(row=row_idx, column=6, value=case.get("po_amount", 0))
            ws.cell(row=row_idx, column=7, value=case.get("variance", 0))
            ws.cell(row=row_idx, column=8, value=f"{case.get('variance_percentage', 0):.1f}%")
            ws.cell(row=row_idx, column=9, value=case.get("status", ""))
            ws.cell(row=row_idx, column=10, value=case.get("resolution", ""))
            ws.cell(row=row_idx, column=11, value=f"{case.get('match_score', 0):.2f}")
            
            # Hyperlinks to documents
            if document_urls and case.get("case_id") in document_urls:
                urls = document_urls[case["case_id"]]
                if "invoice" in urls:
                    cell = ws.cell(row=row_idx, column=12, value="📄 View")
                    cell.hyperlink = urls["invoice"]
                    cell.font = accent_font
                if "purchase_order" in urls:
                    cell = ws.cell(row=row_idx, column=13, value="📄 View")
                    cell.hyperlink = urls["purchase_order"]
                    cell.font = accent_font
            
            ws.cell(row=row_idx, column=14, value=case.get("created_at", ""))
            ws.cell(row=row_idx, column=15, value=case.get("resolved_at", ""))
        
        # Auto-width
        for col in range(1, len(headers) + 1):
            ws.column_dimensions[chr(64 + col) if col <= 26 else f"A{chr(64 + col - 26)}"].width = 12
    
    def _create_vendors_sheet(self, ws, vendors, header_fill, header_font):
        """Create vendor scorecard sheet."""
        from openpyxl.styles import Font
        
        headers = ["Vendor", "Code", "Cases", "Matched", "Discrepancies", 
                   "Disc Rate", "Total Invoiced", "Total Variance", "Grade"]
        
        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col, value=header)
            cell.fill = header_fill
            cell.font = header_font
        
        grade_colors = {
            "A": "28A745", "B": "17A2B8", "C": "FD7E14", 
            "D": "FFC107", "F": "DC3545"
        }
        
        for row_idx, vendor in enumerate(vendors, start=2):
            ws.cell(row=row_idx, column=1, value=vendor.get("vendor_name", ""))
            ws.cell(row=row_idx, column=2, value=vendor.get("vendor_code", ""))
            ws.cell(row=row_idx, column=3, value=vendor.get("total_cases", 0))
            ws.cell(row=row_idx, column=4, value=vendor.get("matched_cases", 0))
            ws.cell(row=row_idx, column=5, value=vendor.get("discrepancy_cases", 0))
            ws.cell(row=row_idx, column=6, value=f"{vendor.get('discrepancy_rate', 0):.1f}%")
            ws.cell(row=row_idx, column=7, value=vendor.get("total_invoiced", 0))
            ws.cell(row=row_idx, column=8, value=vendor.get("total_variance", 0))
            
            grade = vendor.get("quality_grade", "C")
            cell = ws.cell(row=row_idx, column=9, value=grade)
            cell.font = Font(bold=True, color=grade_colors.get(grade, "000000"))
        
        ws.column_dimensions['A'].width = 30
        ws.column_dimensions['G'].width = 15
        ws.column_dimensions['H'].width = 15
    
    def _create_discrepancy_sheet(self, ws, analysis, header_fill, header_font):
        """Create discrepancy analysis sheet."""
        headers = ["Discrepancy Type", "Occurrences", "Total Impact", "Avg Impact"]
        
        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col, value=header)
            cell.fill = header_fill
            cell.font = header_font
        
        for row_idx, (disc_type, data) in enumerate(analysis.items(), start=2):
            ws.cell(row=row_idx, column=1, value=disc_type.replace("_", " ").title())
            ws.cell(row=row_idx, column=2, value=data.get("count", 0))
            ws.cell(row=row_idx, column=3, value=f"${data.get('total_amount', 0):,.2f}")
            ws.cell(row=row_idx, column=4, value=f"${data.get('avg_amount', 0):,.2f}")
        
        ws.column_dimensions['A'].width = 25
        ws.column_dimensions['C'].width = 15
        ws.column_dimensions['D'].width = 15
    
    def _create_metadata_sheet(self, ws, kpis, agent_version, data_hash, bold_font):
        """Create metadata sheet for audit trail."""
        import sys
        
        metadata = [
            ("Report Metadata", ""),
            ("", ""),
            ("Agent Version", agent_version),
            ("PROCTOR Version", "1.0.0"),
            ("Python Version", sys.version.split()[0]),
            ("Generated At (UTC)", datetime.now(timezone.utc).isoformat()),
            ("", ""),
            ("Data Summary", ""),
            ("Total Cases", kpis.get("total_cases", 0)),
            ("Total Amount Processed", f"${kpis.get('total_invoiced', 0):,.2f}"),
            ("", ""),
            ("Integrity Verification", ""),
            ("Data Hash (SHA-256)", data_hash),
            ("", ""),
            ("Notes", ""),
            ("This report was automatically generated by PROCTOR.", ""),
            ("The data hash can be used to verify report integrity.", ""),
        ]
        
        for row_idx, (key, value) in enumerate(metadata, start=1):
            cell_key = ws.cell(row=row_idx, column=1, value=key)
            ws.cell(row=row_idx, column=2, value=value)
            
            if key and not value:
                cell_key.font = bold_font
        
        ws.column_dimensions['A'].width = 30
        ws.column_dimensions['B'].width = 70
