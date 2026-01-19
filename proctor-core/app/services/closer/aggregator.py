"""Data aggregation for reports."""

from decimal import Decimal
from typing import Any

import structlog

from app.db.repositories.reconciliation import ReconciliationRepository
from app.db.repositories.vendors import VendorRepository


logger = structlog.get_logger(__name__)


class DataAggregator:
    """
    Aggregates data from the database for report generation.
    
    Provides pandas-like dict structures for Excel and PDF generators.
    """
    
    def __init__(
        self,
        case_repo: ReconciliationRepository | None = None,
        vendor_repo: VendorRepository | None = None,
    ):
        """
        Initialize aggregator.
        
        Args:
            case_repo: Case repository
            vendor_repo: Vendor repository
        """
        self.case_repo = case_repo or ReconciliationRepository()
        self.vendor_repo = vendor_repo or VendorRepository()
    
    async def get_cases_data(
        self,
        tenant_id: str,
        year: int,
        month: int,
    ) -> list[dict]:
        """
        Get all cases for the period.
        
        Returns list of dicts suitable for DataFrame creation.
        """
        cases = await self.case_repo.list_by_tenant(
            tenant_id=tenant_id,
            year=year,
            month=month,
            limit=10000,
        )
        
        # Transform for reporting
        result = []
        for case in cases:
            # Calculate variance percentage
            invoice_amount = float(case.get("invoice_amount", 0) or 0)
            po_amount = float(case.get("po_amount", 0) or 0)
            variance = float(case.get("po_vs_invoice_diff", 0) or 0)
            variance_pct = abs(variance / po_amount * 100) if po_amount > 0 else 0
            
            result.append({
                "case_id": case.get("id", "")[:8],
                "trace_id": case.get("trace_id", ""),
                "vendor_id": case.get("vendor_id"),
                "po_number": case.get("po_number"),
                "grn_number": case.get("grn_number"),
                "invoice_number": case.get("invoice_number"),
                "currency": case.get("currency", "USD"),
                "po_amount": po_amount,
                "grn_amount": float(case.get("grn_amount", 0) or 0),
                "invoice_amount": invoice_amount,
                "variance": variance,
                "variance_percentage": variance_pct,
                "status": case.get("status"),
                "resolution": case.get("resolution"),
                "match_score": float(case.get("match_score", 0) or 0),
                "confidence_score": float(case.get("confidence_score", 0) or 0),
                "discrepancy_count": len(case.get("discrepancies", [])),
                "created_at": case.get("created_at", "")[:10],
                "resolved_at": (case.get("resolved_at") or "")[:10],
                "resolved_by": case.get("resolved_by"),
            })
        
        return result
    
    async def get_vendor_summary(
        self,
        tenant_id: str,
        year: int,
        month: int,
    ) -> list[dict]:
        """
        Get vendor summary for the period.
        
        Returns vendor scorecard data.
        """
        cases = await self.case_repo.list_by_tenant(
            tenant_id=tenant_id,
            year=year,
            month=month,
            limit=10000,
        )
        
        # Aggregate by vendor
        vendor_stats: dict[str, dict] = {}
        
        for case in cases:
            vendor_id = case.get("vendor_id")
            if not vendor_id:
                vendor_id = "UNKNOWN"
            
            if vendor_id not in vendor_stats:
                vendor_stats[vendor_id] = {
                    "vendor_id": vendor_id,
                    "vendor_code": "",
                    "vendor_name": "Unknown Vendor",
                    "total_cases": 0,
                    "matched_cases": 0,
                    "discrepancy_cases": 0,
                    "total_invoiced": Decimal("0"),
                    "total_variance": Decimal("0"),
                    "match_scores": [],
                }
            
            stats = vendor_stats[vendor_id]
            stats["total_cases"] += 1
            stats["total_invoiced"] += Decimal(str(case.get("invoice_amount", 0) or 0))
            stats["total_variance"] += abs(Decimal(str(case.get("po_vs_invoice_diff", 0) or 0)))
            stats["match_scores"].append(float(case.get("match_score", 0) or 0))
            
            if case.get("status") in ["matched", "approved", "closed"]:
                stats["matched_cases"] += 1
            
            if len(case.get("discrepancies", [])) > 0:
                stats["discrepancy_cases"] += 1
        
        # Get vendor names
        vendors = await self.vendor_repo.list_by_tenant(tenant_id)
        vendor_map = {v["id"]: v for v in vendors}
        
        # Calculate derived metrics
        result = []
        for vendor_id, stats in vendor_stats.items():
            vendor_info = vendor_map.get(vendor_id, {})
            total = stats["total_cases"]
            
            discrepancy_rate = (stats["discrepancy_cases"] / total * 100) if total > 0 else 0
            avg_match_score = sum(stats["match_scores"]) / len(stats["match_scores"]) if stats["match_scores"] else 0
            
            # Calculate grade
            if avg_match_score >= 0.95:
                grade = "A"
            elif avg_match_score >= 0.85:
                grade = "B"
            elif avg_match_score >= 0.70:
                grade = "C"
            elif avg_match_score >= 0.50:
                grade = "D"
            else:
                grade = "F"
            
            result.append({
                "vendor_id": vendor_id,
                "vendor_code": vendor_info.get("vendor_code", stats["vendor_code"]),
                "vendor_name": vendor_info.get("name", stats["vendor_name"]),
                "total_cases": total,
                "matched_cases": stats["matched_cases"],
                "discrepancy_cases": stats["discrepancy_cases"],
                "total_invoiced": float(stats["total_invoiced"]),
                "total_variance": float(stats["total_variance"]),
                "discrepancy_rate": discrepancy_rate,
                "avg_match_score": avg_match_score,
                "quality_grade": grade,
            })
        
        # Sort by total invoiced descending
        result.sort(key=lambda x: x["total_invoiced"], reverse=True)
        
        return result
    
    async def get_kpis(
        self,
        tenant_id: str,
        year: int,
        month: int,
    ) -> dict:
        """
        Calculate KPIs for the period.
        
        Returns dict with all executive metrics.
        """
        summary = await self.case_repo.get_monthly_summary(
            tenant_id=tenant_id,
            year=year,
            month=month,
        )
        
        return {
            "total_cases": summary["total_cases"],
            "total_matched": summary["total_matched"],
            "total_discrepancies": summary["total_discrepancies"],
            "auto_approved": summary["auto_approved"],
            "human_approved": summary["human_approved"],
            "rejected": summary["rejected"],
            "claims_sent": summary["claims_sent"],
            "total_invoiced": float(summary["total_invoiced"]),
            "total_variance": float(summary["total_variance"]),
            "match_rate": summary["match_rate"],
            "auto_approval_rate": summary["auto_approval_rate"],
            "variance_rate": summary["variance_rate"],
            "avg_match_score": summary["avg_match_score"],
            "avg_processing_time_ms": summary["avg_processing_time_ms"],
            "unique_vendors": summary["unique_vendors"],
        }
    
    async def get_discrepancy_analysis(
        self,
        tenant_id: str,
        year: int,
        month: int,
    ) -> dict[str, dict]:
        """
        Analyze discrepancies by type.
        
        Returns breakdown of discrepancy types and their impact.
        """
        cases = await self.case_repo.list_by_tenant(
            tenant_id=tenant_id,
            year=year,
            month=month,
            limit=10000,
        )
        
        analysis: dict[str, dict] = {}
        
        for case in cases:
            for disc in case.get("discrepancies", []):
                disc_type = disc.get("type", "unknown")
                
                if disc_type not in analysis:
                    analysis[disc_type] = {
                        "count": 0,
                        "total_amount": Decimal("0"),
                        "amounts": [],
                    }
                
                analysis[disc_type]["count"] += 1
                
                # Try to get difference amount
                diff = disc.get("difference") or disc.get("difference_amount") or 0
                try:
                    diff_amount = abs(Decimal(str(diff)))
                    analysis[disc_type]["total_amount"] += diff_amount
                    analysis[disc_type]["amounts"].append(float(diff_amount))
                except (ValueError, TypeError):
                    pass
        
        # Calculate averages
        result = {}
        for disc_type, data in analysis.items():
            avg_amount = (
                sum(data["amounts"]) / len(data["amounts"])
                if data["amounts"] else 0
            )
            result[disc_type] = {
                "count": data["count"],
                "total_amount": float(data["total_amount"]),
                "avg_amount": avg_amount,
            }
        
        return result
