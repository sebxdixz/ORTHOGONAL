"""PDF report generator using Jinja2 and WeasyPrint."""

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import structlog

from jinja2 import Environment, FileSystemLoader, select_autoescape


logger = structlog.get_logger(__name__)


class PDFGenerator:
    """
    Generates PDF reports using HTML templates.
    
    Uses:
    - Jinja2 for templating
    - WeasyPrint for PDF generation
    """
    
    def __init__(self, templates_dir: Path | str | None = None):
        """
        Initialize PDF generator.
        
        Args:
            templates_dir: Directory containing HTML templates
        """
        if templates_dir is None:
            # Default to app/templates/reports
            templates_dir = Path(__file__).parent.parent.parent / "templates" / "reports"
        
        self.templates_dir = Path(templates_dir)
        
        self.env = Environment(
            loader=FileSystemLoader(str(self.templates_dir)),
            autoescape=select_autoescape(['html', 'xml']),
        )
    
    def generate(
        self,
        kpis: dict,
        vendors: list[dict],
        discrepancy_analysis: dict,
        tenant_name: str,
        report_period: str,
        output_path: Path | str,
        agent_version: str = "1.0.0",
    ) -> tuple[Path, str, str]:
        """
        Generate PDF report.
        
        Args:
            kpis: KPI metrics
            vendors: Vendor scorecard data
            discrepancy_analysis: Discrepancy breakdown
            tenant_name: Tenant display name
            report_period: Period string (e.g., "January 2026")
            output_path: Output file path
            agent_version: PROCTOR version string
            
        Returns:
            Tuple of (path, data_hash, pdf_hash)
        """
        output_path = Path(output_path)
        
        logger.info(
            "generating_pdf",
            output_path=str(output_path),
            tenant=tenant_name,
            period=report_period,
        )
        
        # Calculate data hash for integrity
        data_hash = self._calculate_data_hash(kpis, vendors)
        
        # Render HTML
        template = self.env.get_template("monthly_report.html")
        
        html_content = template.render(
            tenant_name=tenant_name,
            report_period=report_period,
            generated_at=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
            kpis=kpis,
            vendors=vendors,
            discrepancy_analysis=discrepancy_analysis,
            data_hash=data_hash,
            agent_version=agent_version,
            current_year=datetime.now().year,
        )
        
        # Generate PDF
        try:
            from weasyprint import HTML, CSS
        except ImportError:
            # Fallback: save HTML instead
            logger.warning("weasyprint_not_available", fallback="html")
            html_path = output_path.with_suffix('.html')
            html_path.write_text(html_content, encoding='utf-8')
            return html_path, data_hash, data_hash
        
        # Create PDF
        html = HTML(string=html_content, base_url=str(self.templates_dir))
        html.write_pdf(output_path)
        
        # Calculate PDF hash
        pdf_hash = self._calculate_file_hash(output_path)
        
        logger.info(
            "pdf_generated",
            path=str(output_path),
            data_hash=data_hash[:16],
            pdf_hash=pdf_hash[:16],
        )
        
        return output_path, data_hash, pdf_hash
    
    def _calculate_data_hash(self, kpis: dict, vendors: list[dict]) -> str:
        """
        Calculate SHA-256 hash of report data.
        
        This hash is embedded in the PDF for integrity verification.
        """
        # Create canonical representation
        data = {
            "kpis": {k: str(v) for k, v in sorted(kpis.items())},
            "vendors": sorted(
                [
                    {k: str(v) for k, v in sorted(vendor.items())}
                    for vendor in vendors
                ],
                key=lambda x: x.get("vendor_code", ""),
            ),
        }
        
        canonical = json.dumps(data, sort_keys=True)
        return hashlib.sha256(canonical.encode()).hexdigest()
    
    def _calculate_file_hash(self, file_path: Path) -> str:
        """Calculate SHA-256 hash of file."""
        sha256 = hashlib.sha256()
        with open(file_path, 'rb') as f:
            for chunk in iter(lambda: f.read(8192), b''):
                sha256.update(chunk)
        return sha256.hexdigest()


def calculate_integrity_hash(kpis: dict, vendors: list[dict]) -> str:
    """
    Standalone function to calculate data integrity hash.
    
    Can be used to verify report integrity.
    """
    generator = PDFGenerator()
    return generator._calculate_data_hash(kpis, vendors)


def verify_file_hash(file_path: Path | str, expected_hash: str) -> bool:
    """
    Verify a file's SHA-256 hash.
    
    Args:
        file_path: Path to file
        expected_hash: Expected SHA-256 hash
        
    Returns:
        True if hash matches
    """
    generator = PDFGenerator()
    actual_hash = generator._calculate_file_hash(Path(file_path))
    return actual_hash == expected_hash
