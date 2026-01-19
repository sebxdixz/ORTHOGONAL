# PROCTOR Reporting Engine - The Closer

> **Monthly Audit Reports & Financial Intelligence**  
> *Versión: 1.0.0*

---

## Resumen Ejecutivo

El Reporting Engine genera reportes de auditoría mensuales que consolidan todos los casos de conciliación procesados por PROCTOR. Los reportes son documentos legales internos con integridad criptográfica garantizada.

### Outputs del Sistema

| Formato | Propósito | Audiencia |
|---------|-----------|-----------|
| **PDF** | Reporte ejecutivo, archivo legal | CFO, Auditoría, Legal |
| **Excel** | Análisis detallado, drill-down | Finanzas, Compras, BI |
| **Email** | Distribución automática | Lista de distribución del tenant |

---

## Arquitectura del Motor de Reportes

```
┌─────────────────────────────────────────────────────────────────────┐
│                      MONTHLY CLOSE TRIGGER                          │
│                    (Cron: 1st of month, 6:00 AM)                    │
└────────────────────────────────┬────────────────────────────────────┘
                                 │
                                 ▼
┌─────────────────────────────────────────────────────────────────────┐
│                        MonthlyReporter                              │
│  ┌─────────────────────────────────────────────────────────────┐    │
│  │                     DataAggregator                           │    │
│  │  - Query reconciliation_cases by tenant + month              │    │
│  │  - Group by vendor, calculate KPIs                           │    │
│  │  - Build pandas DataFrames                                   │    │
│  └─────────────────────────────────────────────────────────────┘    │
│                                 │                                   │
│           ┌─────────────────────┼─────────────────────┐             │
│           │                     │                     │             │
│           ▼                     ▼                     ▼             │
│  ┌─────────────────┐   ┌─────────────────┐   ┌─────────────────┐   │
│  │  ExcelGenerator │   │   PDFGenerator  │   │  EmailService   │   │
│  │                 │   │                 │   │                 │   │
│  │  - pandas       │   │  - Jinja2       │   │  - SMTP/SES     │   │
│  │  - openpyxl     │   │  - WeasyPrint   │   │  - Attachments  │   │
│  │  - hyperlinks   │   │  - CSS styling  │   │  - HTML body    │   │
│  └────────┬────────┘   └────────┬────────┘   └────────┬────────┘   │
│           │                     │                     │             │
│           ▼                     ▼                     ▼             │
│  ┌─────────────────────────────────────────────────────────────┐    │
│  │                      StorageService                          │    │
│  │  - Upload to S3/Supabase                                     │    │
│  │  - Generate signed URLs                                      │    │
│  │  - Record in monthly_reports table                           │    │
│  └─────────────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────────────┘
```

---

## Clase: `MonthlyReporter`

### Interfaz Principal

```python
from datetime import date
from dataclasses import dataclass
from pathlib import Path

from app.models.tenant import TenantConfig


@dataclass
class ReportResult:
    """Resultado de la generación de reportes."""
    
    tenant_id: str
    report_year: int
    report_month: int
    
    # Archivos generados
    pdf_path: Path | None
    pdf_url: str | None
    pdf_hash: str  # SHA-256
    
    excel_path: Path | None
    excel_url: str | None
    excel_hash: str
    
    # Métricas
    total_cases: int
    total_amount: Decimal
    generation_time_ms: int
    
    # Distribución
    emails_sent_to: list[str]
    distribution_status: str


class MonthlyReporter:
    """
    Motor de generación de reportes mensuales.
    
    Uso:
        reporter = MonthlyReporter(tenant_config, db_session, storage)
        result = await reporter.generate_monthly_close(year=2026, month=1)
    """
    
    def __init__(
        self,
        tenant_config: TenantConfig,
        db_session: AsyncSession,
        storage_service: StorageService,
        email_service: EmailService,
    ) -> None:
        self.tenant = tenant_config
        self.db = db_session
        self.storage = storage_service
        self.email = email_service
        self.logger = structlog.get_logger(__name__)
    
    async def generate_monthly_close(
        self,
        year: int,
        month: int,
        send_email: bool = True,
    ) -> ReportResult:
        """
        Generar el cierre mensual completo.
        
        Args:
            year: Año del reporte
            month: Mes del reporte (1-12)
            send_email: Enviar por email a la lista de distribución
            
        Returns:
            ReportResult con URLs y métricas
        """
        ...
    
    async def regenerate_report(
        self,
        year: int,
        month: int,
        reason: str,
    ) -> ReportResult:
        """Regenerar un reporte existente (con audit trail)."""
        ...
```

---

## Componente: `DataAggregator`

Extrae y transforma los datos de la base de datos en DataFrames para reportes.

```python
import pandas as pd
from decimal import Decimal
from sqlalchemy import text


class DataAggregator:
    """Agregador de datos para reportes."""
    
    def __init__(self, db_session: AsyncSession, tenant_id: str):
        self.db = db_session
        self.tenant_id = tenant_id
    
    async def get_cases_dataframe(
        self,
        year: int,
        month: int,
    ) -> pd.DataFrame:
        """
        Obtener todos los casos del mes como DataFrame.
        
        Columns:
            - case_id, trace_id
            - vendor_code, vendor_name
            - po_number, grn_number, invoice_number
            - po_amount, grn_amount, invoice_amount
            - po_vs_invoice_diff, variance_percentage
            - status, resolution
            - match_score, confidence_score
            - created_at, resolved_at
            - document_urls (dict)
        """
        query = text("""
            SELECT 
                rc.id AS case_id,
                rc.trace_id,
                v.vendor_code,
                v.name AS vendor_name,
                rc.po_number,
                rc.grn_number,
                rc.invoice_number,
                rc.currency,
                rc.po_amount,
                rc.grn_amount,
                rc.invoice_amount,
                rc.po_vs_invoice_diff,
                CASE 
                    WHEN rc.po_amount > 0 
                    THEN ABS(rc.po_vs_invoice_diff / rc.po_amount * 100)
                    ELSE 0 
                END AS variance_percentage,
                rc.status,
                rc.resolution,
                rc.match_score,
                rc.confidence_score,
                rc.discrepancies,
                rc.created_at,
                rc.resolved_at,
                rc.resolved_by
            FROM reconciliation_cases rc
            LEFT JOIN vendors v ON rc.vendor_id = v.id
            WHERE rc.tenant_id = :tenant_id
              AND rc.fiscal_year = :year
              AND rc.fiscal_month = :month
              AND rc.is_deleted = false
            ORDER BY rc.created_at DESC
        """)
        
        result = await self.db.execute(
            query, 
            {"tenant_id": self.tenant_id, "year": year, "month": month}
        )
        rows = result.fetchall()
        
        return pd.DataFrame(rows, columns=result.keys())
    
    async def get_vendor_summary(
        self,
        year: int,
        month: int,
    ) -> pd.DataFrame:
        """
        Resumen por vendor (Vendor Scorecard).
        
        Columns:
            - vendor_code, vendor_name
            - total_cases, matched_cases, discrepancy_cases
            - total_invoiced, total_variance
            - discrepancy_rate (%)
            - avg_match_score
            - quality_grade (A/B/C/D/F)
        """
        query = text("""
            SELECT * FROM v_vendor_monthly_summary
            WHERE tenant_id = :tenant_id
              AND fiscal_year = :year
              AND fiscal_month = :month
            ORDER BY total_invoiced DESC
        """)
        
        result = await self.db.execute(
            query,
            {"tenant_id": self.tenant_id, "year": year, "month": month}
        )
        
        df = pd.DataFrame(result.fetchall(), columns=result.keys())
        
        # Calcular grade
        df['discrepancy_rate'] = (df['discrepancy_cases'] / df['total_cases'] * 100).round(2)
        df['quality_grade'] = df['avg_match_score'].apply(self._calculate_grade)
        
        return df
    
    async def get_kpis(self, year: int, month: int) -> dict:
        """
        Calcular KPIs ejecutivos del mes.
        
        Returns:
            {
                "total_cases": 150,
                "total_matched": 120,
                "total_discrepancies": 30,
                "match_rate": 80.0,
                "total_invoiced": 1250000.00,
                "total_variance": 15000.00,
                "variance_rate": 1.2,
                "avg_processing_time_ms": 2500,
                "auto_approval_rate": 65.0,
                "top_discrepancy_type": "quantity_mismatch",
                "worst_vendor": {"code": "V003", "name": "Bad Vendor Inc."}
            }
        """
        ...
    
    @staticmethod
    def _calculate_grade(score: float) -> str:
        """Convertir score a grade."""
        if score >= 0.95:
            return "A"
        elif score >= 0.85:
            return "B"
        elif score >= 0.70:
            return "C"
        elif score >= 0.50:
            return "D"
        else:
            return "F"
```

---

## Componente: `ExcelGenerator`

Genera el reporte Excel con múltiples hojas y hipervínculos funcionales.

```python
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, Border, PatternFill
from openpyxl.utils.dataframe import dataframe_to_rows


class ExcelGenerator:
    """Generador de reportes Excel."""
    
    BRAND_COLOR = "1A1A2E"  # ORTHOGONAL brand dark
    ACCENT_COLOR = "4A90D9"  # Accent blue
    
    def generate(
        self,
        cases_df: pd.DataFrame,
        vendor_df: pd.DataFrame,
        kpis: dict,
        document_urls: dict[str, str],
        output_path: Path,
        agent_version: str = "1.0.0",
    ) -> Path:
        """
        Generar archivo Excel completo.
        
        Hojas:
            1. Executive Summary (KPIs)
            2. All Cases (Detalle con hipervínculos)
            3. Vendor Scorecard
            4. Discrepancy Analysis
            5. Metadata (Audit info)
        """
        wb = Workbook()
        
        # Sheet 1: Executive Summary
        self._create_summary_sheet(wb, kpis)
        
        # Sheet 2: All Cases (con hipervínculos)
        self._create_cases_sheet(wb, cases_df, document_urls)
        
        # Sheet 3: Vendor Scorecard
        self._create_vendor_sheet(wb, vendor_df)
        
        # Sheet 4: Discrepancy Analysis
        self._create_discrepancy_sheet(wb, cases_df)
        
        # Sheet 5: Metadata (Audit Trail)
        self._create_metadata_sheet(wb, kpis, agent_version)
        
        # Remove default sheet
        if "Sheet" in wb.sheetnames:
            del wb["Sheet"]
        
        wb.save(output_path)
        return output_path
    
    def _create_cases_sheet(
        self,
        wb: Workbook,
        df: pd.DataFrame,
        document_urls: dict,
    ) -> None:
        """Crear hoja de casos con hipervínculos."""
        ws = wb.create_sheet("All Cases")
        
        # Headers
        headers = [
            "Case ID", "Vendor", "PO #", "Invoice #", "GRN #",
            "PO Amount", "Invoice Amount", "Variance", "Variance %",
            "Status", "Resolution", "Match Score",
            "Invoice Doc", "PO Doc", "GRN Doc",  # Hyperlink columns
            "Created", "Resolved"
        ]
        
        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col, value=header)
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor=self.BRAND_COLOR)
        
        # Data rows
        for row_idx, row in df.iterrows():
            excel_row = row_idx + 2
            
            # Regular data
            ws.cell(row=excel_row, column=1, value=str(row['case_id'])[:8])
            ws.cell(row=excel_row, column=2, value=row['vendor_name'])
            ws.cell(row=excel_row, column=3, value=row['po_number'])
            ws.cell(row=excel_row, column=4, value=row['invoice_number'])
            ws.cell(row=excel_row, column=5, value=row['grn_number'])
            ws.cell(row=excel_row, column=6, value=float(row['po_amount'] or 0))
            ws.cell(row=excel_row, column=7, value=float(row['invoice_amount'] or 0))
            ws.cell(row=excel_row, column=8, value=float(row['po_vs_invoice_diff'] or 0))
            ws.cell(row=excel_row, column=9, value=f"{row['variance_percentage']:.2f}%")
            ws.cell(row=excel_row, column=10, value=row['status'])
            ws.cell(row=excel_row, column=11, value=row['resolution'])
            ws.cell(row=excel_row, column=12, value=float(row['match_score'] or 0))
            
            # Hyperlinks to documents
            case_id = str(row['case_id'])
            if case_id in document_urls:
                docs = document_urls[case_id]
                
                if 'invoice' in docs:
                    cell = ws.cell(row=excel_row, column=13, value="📄 View")
                    cell.hyperlink = docs['invoice']
                    cell.font = Font(color=self.ACCENT_COLOR, underline="single")
                
                if 'purchase_order' in docs:
                    cell = ws.cell(row=excel_row, column=14, value="📄 View")
                    cell.hyperlink = docs['purchase_order']
                    cell.font = Font(color=self.ACCENT_COLOR, underline="single")
                
                if 'goods_receipt' in docs:
                    cell = ws.cell(row=excel_row, column=15, value="📄 View")
                    cell.hyperlink = docs['goods_receipt']
                    cell.font = Font(color=self.ACCENT_COLOR, underline="single")
            
            # Dates
            ws.cell(row=excel_row, column=16, value=str(row['created_at'])[:10])
            ws.cell(row=excel_row, column=17, value=str(row['resolved_at'])[:10] if row['resolved_at'] else "")
        
        # Auto-width columns
        for col in ws.columns:
            max_length = max(len(str(cell.value or "")) for cell in col)
            ws.column_dimensions[col[0].column_letter].width = min(max_length + 2, 40)
    
    def _create_metadata_sheet(
        self,
        wb: Workbook,
        kpis: dict,
        agent_version: str,
    ) -> None:
        """
        Crear hoja de Metadata para audit trail.
        
        Incluye:
        - Versión del agente
        - Timestamp de generación
        - Hash de integridad
        - Parámetros de configuración
        """
        ws = wb.create_sheet("Metadata")
        
        metadata = [
            ("Report Generation", ""),
            ("Agent Version", agent_version),
            ("Generated At", datetime.now(timezone.utc).isoformat()),
            ("Report Type", "Monthly Close"),
            ("", ""),
            ("Data Summary", ""),
            ("Total Cases Processed", kpis.get('total_cases', 0)),
            ("Date Range", f"{kpis.get('start_date')} to {kpis.get('end_date')}"),
            ("", ""),
            ("Integrity", ""),
            ("Data Hash (SHA-256)", kpis.get('data_hash', 'N/A')),
            ("", ""),
            ("System Info", ""),
            ("PROCTOR Version", "1.0.0"),
            ("Python Version", sys.version.split()[0]),
        ]
        
        for row_idx, (key, value) in enumerate(metadata, 1):
            ws.cell(row=row_idx, column=1, value=key)
            ws.cell(row=row_idx, column=2, value=str(value))
            
            if key and not value:  # Section header
                ws.cell(row=row_idx, column=1).font = Font(bold=True)
```

---

## Componente: `PDFGenerator`

Genera reportes PDF profesionales usando Jinja2 + WeasyPrint.

```python
from jinja2 import Environment, FileSystemLoader
from weasyprint import HTML, CSS
import hashlib


class PDFGenerator:
    """Generador de reportes PDF con diseño corporativo."""
    
    def __init__(self, templates_dir: Path):
        self.env = Environment(
            loader=FileSystemLoader(templates_dir),
            autoescape=True,
        )
        self.css_path = templates_dir / "styles" / "report.css"
    
    def generate(
        self,
        kpis: dict,
        vendor_df: pd.DataFrame,
        discrepancy_analysis: dict,
        tenant_name: str,
        report_period: str,
        output_path: Path,
    ) -> tuple[Path, str]:
        """
        Generar PDF de reporte.
        
        Returns:
            Tuple de (path, sha256_hash)
        """
        # Calcular hash de integridad de los datos
        data_hash = self._calculate_data_hash(kpis, vendor_df)
        
        # Renderizar template
        template = self.env.get_template("monthly_report.html")
        html_content = template.render(
            tenant_name=tenant_name,
            report_period=report_period,
            generated_at=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
            kpis=kpis,
            vendors=vendor_df.to_dict('records'),
            discrepancy_analysis=discrepancy_analysis,
            data_hash=data_hash,
            current_year=datetime.now().year,
        )
        
        # Generar PDF
        css = CSS(filename=str(self.css_path))
        html = HTML(string=html_content)
        html.write_pdf(output_path, stylesheets=[css])
        
        # Calcular hash del PDF generado
        pdf_hash = self._calculate_file_hash(output_path)
        
        return output_path, pdf_hash
    
    def _calculate_data_hash(
        self,
        kpis: dict,
        vendor_df: pd.DataFrame,
    ) -> str:
        """Calcular SHA-256 de los datos del reporte."""
        import json
        
        data_string = json.dumps({
            "kpis": kpis,
            "vendors": vendor_df.to_dict('records'),
        }, sort_keys=True, default=str)
        
        return hashlib.sha256(data_string.encode()).hexdigest()
    
    def _calculate_file_hash(self, file_path: Path) -> str:
        """Calcular SHA-256 del archivo."""
        sha256 = hashlib.sha256()
        with open(file_path, 'rb') as f:
            for chunk in iter(lambda: f.read(8192), b''):
                sha256.update(chunk)
        return sha256.hexdigest()
```

### Template HTML: `monthly_report.html`

```html
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>PROCTOR Monthly Report - {{ report_period }}</title>
    <link rel="stylesheet" href="styles/report.css">
</head>
<body>
    <!-- Header -->
    <header class="report-header">
        <div class="logo">
            <span class="logo-text">ORTHOGONAL</span>
            <span class="logo-subtitle">PROCTOR</span>
        </div>
        <div class="report-title">
            <h1>Monthly Reconciliation Report</h1>
            <p class="period">{{ report_period }}</p>
            <p class="tenant">{{ tenant_name }}</p>
        </div>
    </header>

    <!-- Executive Summary -->
    <section class="executive-summary">
        <h2>Executive Summary</h2>
        
        <div class="kpi-grid">
            <div class="kpi-card">
                <span class="kpi-value">{{ kpis.total_cases }}</span>
                <span class="kpi-label">Total Cases</span>
            </div>
            <div class="kpi-card highlight">
                <span class="kpi-value">{{ "%.1f"|format(kpis.match_rate) }}%</span>
                <span class="kpi-label">Match Rate</span>
            </div>
            <div class="kpi-card">
                <span class="kpi-value">${{ "{:,.2f}"|format(kpis.total_invoiced) }}</span>
                <span class="kpi-label">Total Invoiced</span>
            </div>
            <div class="kpi-card {% if kpis.variance_rate > 5 %}alert{% endif %}">
                <span class="kpi-value">${{ "{:,.2f}"|format(kpis.total_variance) }}</span>
                <span class="kpi-label">Total Variance</span>
            </div>
        </div>
        
        <div class="summary-stats">
            <table>
                <tr>
                    <td>Auto-Approved</td>
                    <td class="value">{{ kpis.auto_approved }} ({{ "%.1f"|format(kpis.auto_approval_rate) }}%)</td>
                </tr>
                <tr>
                    <td>Human-Approved</td>
                    <td class="value">{{ kpis.human_approved }}</td>
                </tr>
                <tr>
                    <td>Rejected</td>
                    <td class="value">{{ kpis.rejected }}</td>
                </tr>
                <tr>
                    <td>Claims Sent</td>
                    <td class="value">{{ kpis.claims_sent }}</td>
                </tr>
            </table>
        </div>
    </section>

    <!-- Discrepancy Analysis -->
    <section class="discrepancy-analysis">
        <h2>Discrepancy Analysis</h2>
        <p class="section-subtitle">Where money is being lost</p>
        
        <div class="discrepancy-breakdown">
            {% for disc_type, data in discrepancy_analysis.by_type.items() %}
            <div class="disc-item">
                <span class="disc-type">{{ disc_type | replace('_', ' ') | title }}</span>
                <span class="disc-count">{{ data.count }} cases</span>
                <span class="disc-amount">${{ "{:,.2f}"|format(data.total_amount) }}</span>
            </div>
            {% endfor %}
        </div>
    </section>

    <!-- Vendor Scorecard -->
    <section class="vendor-scorecard">
        <h2>Vendor Scorecard</h2>
        <p class="section-subtitle">Performance by supplier</p>
        
        <table class="vendor-table">
            <thead>
                <tr>
                    <th>Vendor</th>
                    <th>Cases</th>
                    <th>Discrepancies</th>
                    <th>Disc. Rate</th>
                    <th>Total Amount</th>
                    <th>Grade</th>
                </tr>
            </thead>
            <tbody>
                {% for vendor in vendors %}
                <tr>
                    <td>{{ vendor.vendor_name }}</td>
                    <td class="center">{{ vendor.total_cases }}</td>
                    <td class="center">{{ vendor.discrepancy_cases }}</td>
                    <td class="center">{{ "%.1f"|format(vendor.discrepancy_rate) }}%</td>
                    <td class="right">${{ "{:,.2f}"|format(vendor.total_invoiced) }}</td>
                    <td class="center grade-{{ vendor.quality_grade }}">{{ vendor.quality_grade }}</td>
                </tr>
                {% endfor %}
            </tbody>
        </table>
    </section>

    <!-- Footer with Hash -->
    <footer class="report-footer">
        <div class="footer-left">
            <p>Generated: {{ generated_at }}</p>
            <p>PROCTOR Agent v1.0.0</p>
        </div>
        <div class="footer-center">
            <p class="legal-notice">This document is an official audit record.</p>
        </div>
        <div class="footer-right">
            <p class="hash-label">Integrity Hash (SHA-256):</p>
            <p class="hash-value">{{ data_hash[:32] }}</p>
            <p class="hash-value">{{ data_hash[32:] }}</p>
        </div>
        <div class="page-number">
            Page <span class="page"></span> of <span class="topage"></span>
        </div>
    </footer>

    <div class="copyright">
        © {{ current_year }} ORTHOGONAL. All rights reserved.
    </div>
</body>
</html>
```

### CSS: `report.css`

```css
/* ORTHOGONAL PROCTOR Report Styles */
/* Minimalist, Black & White, Corporate */

@page {
    size: A4;
    margin: 2cm 1.5cm;
    
    @bottom-center {
        content: "Page " counter(page) " of " counter(pages);
        font-size: 9pt;
        color: #666;
    }
}

:root {
    --brand-dark: #1A1A2E;
    --brand-accent: #4A90D9;
    --text-primary: #1A1A2E;
    --text-secondary: #666666;
    --border-color: #E0E0E0;
    --background-light: #F8F9FA;
    --success: #28A745;
    --warning: #FFC107;
    --danger: #DC3545;
}

body {
    font-family: 'Helvetica Neue', Arial, sans-serif;
    font-size: 10pt;
    line-height: 1.5;
    color: var(--text-primary);
    margin: 0;
    padding: 0;
}

/* Header */
.report-header {
    display: flex;
    justify-content: space-between;
    align-items: flex-end;
    border-bottom: 3px solid var(--brand-dark);
    padding-bottom: 1rem;
    margin-bottom: 2rem;
}

.logo-text {
    font-size: 24pt;
    font-weight: 700;
    letter-spacing: 2px;
    color: var(--brand-dark);
}

.logo-subtitle {
    display: block;
    font-size: 10pt;
    letter-spacing: 4px;
    color: var(--text-secondary);
}

.report-title h1 {
    font-size: 14pt;
    font-weight: 400;
    margin: 0;
    text-align: right;
}

.report-title .period {
    font-size: 18pt;
    font-weight: 700;
    margin: 0.25rem 0;
    text-align: right;
}

.report-title .tenant {
    font-size: 10pt;
    color: var(--text-secondary);
    text-align: right;
    margin: 0;
}

/* Section Headers */
h2 {
    font-size: 14pt;
    font-weight: 600;
    color: var(--brand-dark);
    border-bottom: 1px solid var(--border-color);
    padding-bottom: 0.5rem;
    margin-top: 2rem;
    margin-bottom: 1rem;
}

.section-subtitle {
    font-size: 9pt;
    color: var(--text-secondary);
    margin-top: -0.5rem;
    margin-bottom: 1rem;
}

/* KPI Grid */
.kpi-grid {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 1rem;
    margin-bottom: 1.5rem;
}

.kpi-card {
    background: var(--background-light);
    border: 1px solid var(--border-color);
    padding: 1rem;
    text-align: center;
}

.kpi-card.highlight {
    border-color: var(--brand-dark);
    border-width: 2px;
}

.kpi-card.alert {
    border-color: var(--danger);
    background: #FFF5F5;
}

.kpi-value {
    display: block;
    font-size: 20pt;
    font-weight: 700;
    color: var(--brand-dark);
}

.kpi-label {
    display: block;
    font-size: 8pt;
    color: var(--text-secondary);
    text-transform: uppercase;
    letter-spacing: 1px;
    margin-top: 0.25rem;
}

/* Tables */
table {
    width: 100%;
    border-collapse: collapse;
    font-size: 9pt;
}

th {
    background: var(--brand-dark);
    color: white;
    padding: 0.5rem;
    text-align: left;
    font-weight: 500;
}

td {
    padding: 0.5rem;
    border-bottom: 1px solid var(--border-color);
}

td.center { text-align: center; }
td.right { text-align: right; }

/* Grade Colors */
.grade-A { color: var(--success); font-weight: 700; }
.grade-B { color: #17A2B8; font-weight: 600; }
.grade-C { color: var(--warning); font-weight: 600; }
.grade-D { color: #FD7E14; font-weight: 600; }
.grade-F { color: var(--danger); font-weight: 700; }

/* Footer */
.report-footer {
    position: fixed;
    bottom: 0;
    left: 0;
    right: 0;
    display: flex;
    justify-content: space-between;
    align-items: flex-end;
    padding: 1rem 0;
    border-top: 1px solid var(--border-color);
    font-size: 7pt;
    color: var(--text-secondary);
}

.hash-label {
    font-weight: 600;
    margin-bottom: 0.25rem;
}

.hash-value {
    font-family: 'Courier New', monospace;
    font-size: 6pt;
    word-break: break-all;
    margin: 0;
}

.legal-notice {
    text-transform: uppercase;
    letter-spacing: 1px;
}

.copyright {
    text-align: center;
    font-size: 8pt;
    color: var(--text-secondary);
    margin-top: 2rem;
}
```

---

## Componente: `EmailService`

Envía el reporte por email con ambos archivos adjuntos.

```python
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email.mime.text import MIMEText
from email import encoders
import smtplib


class ReportEmailService:
    """Servicio de envío de reportes por email."""
    
    def __init__(self, smtp_config: dict):
        self.host = smtp_config['host']
        self.port = smtp_config['port']
        self.username = smtp_config['username']
        self.password = smtp_config['password']
        self.from_email = smtp_config.get('from_email', 'proctor@orthogonal.io')
    
    async def send_monthly_report(
        self,
        recipients: list[str],
        tenant_name: str,
        report_period: str,
        pdf_path: Path,
        excel_path: Path,
        kpis: dict,
    ) -> bool:
        """
        Enviar reporte mensual.
        
        Returns:
            True si todos los emails fueron enviados
        """
        subject = f"[PROCTOR] Monthly Report - {tenant_name} - {report_period}"
        
        html_body = self._build_email_body(tenant_name, report_period, kpis)
        
        msg = MIMEMultipart('mixed')
        msg['Subject'] = subject
        msg['From'] = f"PROCTOR Reports <{self.from_email}>"
        msg['To'] = ', '.join(recipients)
        
        # HTML body
        msg.attach(MIMEText(html_body, 'html'))
        
        # Attachments
        for file_path, filename in [
            (pdf_path, f"PROCTOR_Report_{report_period}.pdf"),
            (excel_path, f"PROCTOR_Report_{report_period}.xlsx"),
        ]:
            with open(file_path, 'rb') as f:
                part = MIMEBase('application', 'octet-stream')
                part.set_payload(f.read())
                encoders.encode_base64(part)
                part.add_header(
                    'Content-Disposition',
                    f'attachment; filename="{filename}"'
                )
                msg.attach(part)
        
        # Send
        try:
            with smtplib.SMTP(self.host, self.port) as server:
                server.starttls()
                server.login(self.username, self.password)
                server.send_message(msg)
            return True
        except Exception as e:
            logger.exception("email_send_failed", error=str(e))
            return False
    
    def _build_email_body(
        self,
        tenant_name: str,
        report_period: str,
        kpis: dict,
    ) -> str:
        """Construir cuerpo HTML del email."""
        return f"""
        <html>
        <body style="font-family: Arial, sans-serif; color: #1A1A2E;">
            <h2 style="color: #1A1A2E;">PROCTOR Monthly Report</h2>
            <p><strong>{tenant_name}</strong> - {report_period}</p>
            
            <h3>Quick Summary</h3>
            <table style="border-collapse: collapse;">
                <tr>
                    <td style="padding: 8px; border: 1px solid #ddd;">Total Cases</td>
                    <td style="padding: 8px; border: 1px solid #ddd;"><strong>{kpis['total_cases']}</strong></td>
                </tr>
                <tr>
                    <td style="padding: 8px; border: 1px solid #ddd;">Match Rate</td>
                    <td style="padding: 8px; border: 1px solid #ddd;"><strong>{kpis['match_rate']:.1f}%</strong></td>
                </tr>
                <tr>
                    <td style="padding: 8px; border: 1px solid #ddd;">Total Invoiced</td>
                    <td style="padding: 8px; border: 1px solid #ddd;"><strong>${kpis['total_invoiced']:,.2f}</strong></td>
                </tr>
            </table>
            
            <p style="margin-top: 20px;">
                Please find attached:
                <ul>
                    <li>PDF Report (Executive Summary)</li>
                    <li>Excel Report (Detailed Data with Hyperlinks)</li>
                </ul>
            </p>
            
            <hr style="border: none; border-top: 1px solid #ddd; margin: 20px 0;">
            <p style="font-size: 11px; color: #666;">
                This is an automated report from PROCTOR by ORTHOGONAL.<br>
                Do not reply to this email.
            </p>
        </body>
        </html>
        """
```

---

## Cron Job: `generate_monthly_close`

```python
from datetime import datetime, timedelta
from celery import Celery

app = Celery('proctor')


@app.task(bind=True, max_retries=3)
def generate_monthly_close(self, tenant_id: str = None):
    """
    Tarea programada para generar cierre mensual.
    
    Ejecutar el día 1 de cada mes a las 6:00 AM (hora del servidor).
    Si tenant_id es None, genera para todos los tenants activos.
    
    Cron: 0 6 1 * *
    """
    import asyncio
    from app.services.tenant import TenantService
    from app.services.closer import MonthlyReporter
    
    # Calcular mes anterior
    today = datetime.now()
    first_of_month = today.replace(day=1)
    last_month = first_of_month - timedelta(days=1)
    year = last_month.year
    month = last_month.month
    
    async def run():
        tenant_service = TenantService()
        
        if tenant_id:
            tenants = [await tenant_service.get_by_id(tenant_id)]
        else:
            tenants = await tenant_service.get_all_active()
        
        results = []
        for tenant in tenants:
            try:
                reporter = MonthlyReporter(tenant, ...)
                result = await reporter.generate_monthly_close(year, month)
                results.append({
                    "tenant_id": tenant.tenant_id,
                    "status": "success",
                    "pdf_url": result.pdf_url,
                    "excel_url": result.excel_url,
                })
            except Exception as e:
                results.append({
                    "tenant_id": tenant.tenant_id,
                    "status": "error",
                    "error": str(e),
                })
        
        return results
    
    return asyncio.run(run())


# Configuración del schedule
app.conf.beat_schedule = {
    'monthly-close-all-tenants': {
        'task': 'generate_monthly_close',
        'schedule': crontab(hour=6, minute=0, day_of_month=1),
    },
}
```

---

## Audit Trail Compliance

### Hash de Integridad

El PDF incluye un hash SHA-256 calculado a partir de:
1. KPIs del periodo
2. Lista de vendors con sus métricas
3. Timestamp de generación

```python
def calculate_report_hash(kpis: dict, vendors: list) -> str:
    """
    Calcular hash de integridad del reporte.
    
    Este hash se imprime en el pie de página del PDF
    y se almacena en la tabla monthly_reports.
    
    Cualquier modificación a los datos invalidaría el hash.
    """
    import json
    import hashlib
    
    canonical_data = json.dumps({
        "kpis": kpis,
        "vendors": sorted(vendors, key=lambda x: x['vendor_code']),
    }, sort_keys=True, default=str)
    
    return hashlib.sha256(canonical_data.encode()).hexdigest()
```

### Excel Metadata Tab

La pestaña "Metadata" incluye:
- Versión del agente PROCTOR
- Timestamp de generación (UTC)
- Rango de datos incluidos
- Hash de los datos
- Versión de Python utilizada

---

*Última actualización: 2026-01-19*
