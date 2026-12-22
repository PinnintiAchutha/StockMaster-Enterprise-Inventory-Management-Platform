"""Enterprise reporting engine supporting PDF, Excel, CSV, and JSON exports."""

from __future__ import annotations

import io
import json
import secrets
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import openpyxl
import pandas as pd
from openpyxl.styles import Font, PatternFill
from reportlab.lib import colors
from reportlab.lib.pagesizes import landscape, letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy import select
from sqlalchemy.orm import Session

from stockmaster.core.config import get_settings
from stockmaster.core.exceptions import BusinessRuleError
from stockmaster.models import (
    InventoryItem,
    Product,
    PurchaseOrder,
    ReportExecution,
    SalesOrder,
    StockMovement,
    StockReconciliation,
    User,
    Warehouse,
)
from stockmaster.repositories.audit_repo import ReportExecutionRepository
from stockmaster.services.analytics_service import AnalyticsService
from stockmaster.services.warehouse_service import WarehouseService

SUPPORTED_REPORTS = {
    "daily_inventory",
    "weekly_inventory",
    "monthly_inventory",
    "annual_inventory",
    "purchase_report",
    "sales_report",
    "profit_and_loss",
    "supplier_report",
    "product_performance",
    "stock_movement",
    "low_stock",
    "expiry_report",
    "warehouse_report",
    "inventory_valuation",
    "stock_audit",
}


class ReportingService:
    """Generates structured business reports and exports to PDF, Excel, CSV, and JSON."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.settings = get_settings()
        self.exec_repo = ReportExecutionRepository(db)
        self.analytics = AnalyticsService(db)
        self.warehouse_svc = WarehouseService(db)

    def build_report_rows(
        self,
        report_type: str,
        *,
        start_date: date | None = None,
        end_date: date | None = None,
        warehouse_id: int | None = None,
    ) -> list[dict[str, Any]]:
        """Assemble rows for the requested enterprise report type."""
        if report_type not in SUPPORTED_REPORTS:
            raise BusinessRuleError(f"Unsupported report type '{report_type}'.")

        today = date.today()
        if report_type == "daily_inventory" and start_date is None:
            start_date = today
        elif report_type == "weekly_inventory" and start_date is None:
            start_date = today - timedelta(days=7)
        elif report_type == "monthly_inventory" and start_date is None:
            start_date = today - timedelta(days=30)
        elif report_type == "annual_inventory" and start_date is None:
            start_date = today - timedelta(days=365)

        if report_type in {
            "daily_inventory",
            "weekly_inventory",
            "monthly_inventory",
            "annual_inventory",
        }:
            stmt = select(InventoryItem, Product, Warehouse).join(
                Product, Product.id == InventoryItem.product_id
            ).join(Warehouse, Warehouse.id == InventoryItem.warehouse_id)
            if warehouse_id is not None:
                stmt = stmt.where(InventoryItem.warehouse_id == warehouse_id)
            rows = []
            for inv, prod, wh in self.db.execute(stmt).all():
                rows.append(
                    {
                        "sku": prod.sku,
                        "product_name": prod.name,
                        "warehouse": wh.name,
                        "on_hand": inv.quantity_on_hand,
                        "reserved": inv.quantity_reserved,
                        "available": inv.quantity_available,
                        "avg_cost": float(inv.average_cost),
                        "stock_value": float(round(inv.stock_value, 2)),
                    }
                )
            return rows

        if report_type == "purchase_report":
            stmt = select(PurchaseOrder).where(PurchaseOrder.is_deleted.is_(False))
            if start_date:
                stmt = stmt.where(PurchaseOrder.order_date >= start_date)
            if end_date:
                stmt = stmt.where(PurchaseOrder.order_date <= end_date)
            if warehouse_id:
                stmt = stmt.where(PurchaseOrder.warehouse_id == warehouse_id)
            return [
                {
                    "po_number": po.po_number,
                    "supplier_id": po.supplier_id,
                    "warehouse_id": po.warehouse_id,
                    "status": po.status,
                    "order_date": po.order_date.isoformat(),
                    "total_amount": float(po.total_amount),
                    "amount_paid": float(po.amount_paid),
                }
                for po in self.db.execute(stmt).scalars().all()
            ]

        if report_type == "sales_report":
            stmt = select(SalesOrder).where(SalesOrder.is_deleted.is_(False))
            if start_date:
                stmt = stmt.where(SalesOrder.order_date >= start_date)
            if end_date:
                stmt = stmt.where(SalesOrder.order_date <= end_date)
            if warehouse_id:
                stmt = stmt.where(SalesOrder.warehouse_id == warehouse_id)
            return [
                {
                    "so_number": so.so_number,
                    "customer_id": so.customer_id,
                    "warehouse_id": so.warehouse_id,
                    "status": so.status,
                    "order_date": so.order_date.isoformat(),
                    "total_amount": float(so.total_amount),
                    "amount_paid": float(so.amount_paid),
                }
                for so in self.db.execute(stmt).scalars().all()
            ]

        if report_type == "profit_and_loss":
            return [item.model_dump() for item in self.analytics.get_product_profitability()]

        if report_type == "supplier_report":
            return [item.model_dump() for item in self.analytics.get_supplier_performance()]

        if report_type == "product_performance":
            return [item.model_dump() for item in self.analytics.get_product_profitability()]

        if report_type == "stock_movement":
            stmt = select(StockMovement).order_by(StockMovement.occurred_at.desc()).limit(500)
            if warehouse_id:
                stmt = stmt.where(StockMovement.warehouse_id == warehouse_id)
            return [
                {
                    "id": m.id,
                    "product_id": m.product_id,
                    "warehouse_id": m.warehouse_id,
                    "type": m.movement_type,
                    "change": m.quantity_change,
                    "before": m.quantity_before,
                    "after": m.quantity_after,
                    "reference": m.reference_number or "",
                    "occurred_at": m.occurred_at.isoformat(),
                }
                for m in self.db.execute(stmt).scalars().all()
            ]

        if report_type == "low_stock":
            return [
                item.model_dump()
                for item in self.analytics.get_reorder_suggestions(warehouse_id=warehouse_id)
            ]

        if report_type == "expiry_report":
            batches = self.analytics.batch_repo.list_expiring_within(self.settings.expiry_warning_days)
            return [
                {
                    "batch_number": b.batch_number,
                    "product_id": b.product_id,
                    "warehouse_id": b.warehouse_id,
                    "expiry_date": b.expiry_date.isoformat() if b.expiry_date else "",
                    "remaining_quantity": b.remaining_quantity,
                    "unit_cost": float(b.unit_cost),
                }
                for b in batches
            ]

        if report_type == "warehouse_report":
            return self.warehouse_svc.get_utilization_report()

        if report_type == "inventory_valuation":
            return [item.model_dump() for item in self.analytics.get_valuation_comparison()]

        if report_type == "stock_audit":
            recons = list(self.db.execute(select(StockReconciliation)).scalars().all())
            return [
                {
                    "reconciliation_number": r.reconciliation_number,
                    "warehouse_id": r.warehouse_id,
                    "product_id": r.product_id,
                    "system_qty": r.system_quantity,
                    "counted_qty": r.counted_quantity,
                    "discrepancy": r.discrepancy,
                    "discrepancy_value": float(r.discrepancy_value),
                    "status": r.status,
                }
                for r in recons
            ]

        return []

    def export_report(
        self,
        report_type: str,
        export_format: str,
        *,
        start_date: date | None = None,
        end_date: date | None = None,
        warehouse_id: int | None = None,
        actor: User | None = None,
    ) -> tuple[bytes, str, str]:
        """Generate a report, persist execution history, and return (bytes, media_type, filename)."""
        rows = self.build_report_rows(
            report_type,
            start_date=start_date,
            end_date=end_date,
            warehouse_id=warehouse_id,
        )
        fmt = export_format.lower()
        stamp = datetime.now(UTC).strftime("%Y%m%d_%H%M%S")
        filename = f"stockmaster_{report_type}_{stamp}.{fmt}"

        if fmt == "json":
            payload_bytes = json.dumps(rows, indent=2, default=str).encode("utf-8")
            media_type = "application/json"
        elif fmt == "csv":
            df = pd.DataFrame(rows)
            payload_bytes = df.to_csv(index=False).encode("utf-8")
            media_type = "text/csv"
        elif fmt == "xlsx":
            payload_bytes = self._to_excel_bytes(report_type, rows)
            media_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        elif fmt == "pdf":
            payload_bytes = self._to_pdf_bytes(report_type, rows)
            media_type = "application/pdf"
        else:
            raise BusinessRuleError(f"Unsupported export format '{export_format}'.")

        self.settings.ensure_directories()
        out_path: Path = self.settings.export_dir / f"{secrets.token_hex(3)}_{filename}"
        out_path.write_bytes(payload_bytes)

        self.exec_repo.create(
            ReportExecution(
                report_type=report_type,
                export_format=fmt,
                parameters_json=json.dumps(
                    {
                        "start_date": start_date.isoformat() if start_date else None,
                        "end_date": end_date.isoformat() if end_date else None,
                        "warehouse_id": warehouse_id,
                    }
                ),
                file_path=str(out_path),
                row_count=len(rows),
                generated_by=actor.id if actor else None,
            )
        )
        self.db.commit()
        return payload_bytes, media_type, filename

    def _to_excel_bytes(self, title: str, rows: list[dict[str, Any]]) -> bytes:
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = title[:31]

        if not rows:
            ws.append(["No data available for selected filters"])
        else:
            headers = list(rows[0].keys())
            ws.append(headers)
            header_fill = PatternFill(start_color="1E3A5F", end_color="1E3A5F", fill_type="solid")
            header_font = Font(color="FFFFFF", bold=True)
            for cell in ws[1]:
                cell.fill = header_fill
                cell.font = header_font
            for row in rows:
                ws.append([str(row.get(h, "")) if isinstance(row.get(h), (dict, list)) else row.get(h) for h in headers])

        buf = io.BytesIO()
        wb.save(buf)
        return buf.getvalue()

    def _to_pdf_bytes(self, title: str, rows: list[dict[str, Any]]) -> bytes:
        buf = io.BytesIO()
        doc = SimpleDocTemplate(buf, pagesize=landscape(letter), title=f"StockMaster - {title}")
        styles = getSampleStyleSheet()
        elements: list[Any] = [
            Paragraph(f"StockMaster Enterprise Report: {title.replace('_', ' ').title()}", styles["Title"]),
            Paragraph(f"Generated: {datetime.now(UTC).strftime('%Y-%m-%d %H:%M UTC')}", styles["Normal"]),
            Spacer(1, 14),
        ]

        if not rows:
            elements.append(Paragraph("No records found for the specified criteria.", styles["Normal"]))
        else:
            headers = list(rows[0].keys())[:8]
            table_data = [headers] + [
                [str(r.get(h, ""))[:30] for h in headers] for r in rows[:200]
            ]
            table = Table(table_data, repeatRows=1)
            table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E3A5F")),
                        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                        ("FONTSIZE", (0, 0), (-1, -1), 8),
                        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F4F6F9")]),
                    ]
                )
            )
            elements.append(table)

        doc.build(elements)
        return buf.getvalue()
