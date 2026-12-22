"""Executive Operations Pack generator (Excel & JSON) across Phase 4 modules."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import openpyxl
from sqlalchemy import select
from sqlalchemy.orm import Session

from stockmaster.core.config import get_settings
from stockmaster.models.landed_cost import LandedCostVoucher
from stockmaster.models.procurement_budget import DepartmentPurchaseBudget
from stockmaster.models.quality_control import QualityInspectionLot, SupplierRebateAgreement
from stockmaster.models.sales_commission import SalesCommissionLedger
from stockmaster.models.warehouse_p4 import WarehouseAuditSession


class ExecutivePackService:
    """Compile cross-module operational metrics into JSON and multi-sheet Excel packs."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def build_summary_payload(self) -> dict[str, Any]:
        """Aggregate live metrics from QC, Commissions, Landed Cost, Audits, and Budgets."""
        lots = list(self.db.scalars(select(QualityInspectionLot)).all())
        released = sum(1 for lot in lots if lot.disposition == "released")
        rejected = sum(1 for lot in lots if lot.disposition == "rejected")

        commissions = list(self.db.scalars(select(SalesCommissionLedger)).all())
        total_comm = sum((Decimal(c.commission_amount) for c in commissions), Decimal("0.00"))

        vouchers = list(self.db.scalars(select(LandedCostVoucher)).all())
        total_landed = sum((Decimal(v.total_landed_overhead) for v in vouchers), Decimal("0.00"))

        rebates = list(self.db.scalars(select(SupplierRebateAgreement)).all())
        total_rebates = sum((Decimal(r.rebate_earned) for r in rebates), Decimal("0.00"))

        budgets = list(self.db.scalars(select(DepartmentPurchaseBudget)).all())
        total_budget = sum((Decimal(b.allocated_amount) for b in budgets), Decimal("0.00"))
        total_spent = sum((Decimal(b.spent_amount) for b in budgets), Decimal("0.00"))

        audits = list(self.db.scalars(select(WarehouseAuditSession)).all())

        return {
            "generated_at": datetime.now(UTC).isoformat(),
            "quality_control": {
                "total_lots": len(lots),
                "released_lots": released,
                "rejected_lots": rejected,
            },
            "commissions": {
                "ledger_entries": len(commissions),
                "total_commission_amount": float(total_comm),
            },
            "landed_cost": {
                "voucher_count": len(vouchers),
                "total_overhead_allocated": float(total_landed),
            },
            "rebates": {
                "agreement_count": len(rebates),
                "total_rebate_earned": float(total_rebates),
            },
            "purchase_budgets": {
                "department_count": len(budgets),
                "total_allocated": float(total_budget),
                "total_spent": float(total_spent),
            },
            "warehouse_audits": {
                "total_sessions": len(audits),
                "completed_sessions": sum(1 for a in audits if a.status == "completed"),
            },
        }

    def export_excel_pack(self, output_path: Path | None = None) -> Path:
        """Generate a multi-sheet executive operations workbook locally."""
        settings = get_settings()
        settings.ensure_directories()
        target = output_path or (
            settings.export_dir / f"executive_pack_{datetime.now(UTC).strftime('%Y%m%d_%H%M%S')}.xlsx"
        )

        wb = openpyxl.Workbook()
        ws_summary = wb.active
        ws_summary.title = "Executive Summary"
        ws_summary.append(["Section", "Metric", "Value"])

        payload = self.build_summary_payload()
        for section, metrics in payload.items():
            if isinstance(metrics, dict):
                for k, v in metrics.items():
                    ws_summary.append([section, k, v])

        ws_qc = wb.create_sheet("QC Lots")
        ws_qc.append(["Lot Number", "Product ID", "Inspected", "Failed", "Defect %", "Disposition"])
        for lot in self.db.scalars(select(QualityInspectionLot)).all():
            ws_qc.append(
                [
                    lot.lot_number,
                    lot.product_id,
                    lot.inspected_qty,
                    lot.failed_qty,
                    float(lot.defect_rate_pct),
                    lot.disposition,
                ]
            )

        ws_comm = wb.create_sheet("Commissions")
        ws_comm.append(["Sales Order ID", "Rep", "Order Amount", "Rate %", "Commission", "Status"])
        for c in self.db.scalars(select(SalesCommissionLedger)).all():
            ws_comm.append(
                [
                    c.sales_order_id,
                    c.rep_username,
                    float(c.order_amount),
                    float(c.commission_rate_pct),
                    float(c.commission_amount),
                    c.status,
                ]
            )

        wb.save(target)
        return target
