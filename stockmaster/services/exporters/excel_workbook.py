"""Multi-Sheet Styled Executive Excel Workbook Generator using OpenPyXL."""

from __future__ import annotations

import io
from typing import Any

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from sqlalchemy.orm import Session

from stockmaster.services.analytics_service import AnalyticsService
from stockmaster.services.intelligence.abc_xyz import ABCXYZAnalyzer
from stockmaster.services.intelligence.aging_analyzer import InventoryAgingAnalyzer
from stockmaster.services.intelligence.supplier_scorecard import SupplierScorecardEngine


class ExecutiveWorkbookExporter:
    """Builds a formatted multi-tab Excel workbook for executive inventory review."""

    HEADER_FILL = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
    HEADER_FONT = Font(color="FFFFFF", bold=True, size=10)

    def __init__(self, db: Session) -> None:
        self.db = db

    def _write_sheet(self, wb: openpyxl.Workbook, title: str, rows: list[dict[str, Any]]) -> None:
        ws = wb.create_sheet(title=title[:31])
        if not rows:
            ws.append(["No data available"])
            return
        headers = list(rows[0].keys())
        ws.append(headers)
        for cell in ws[1]:
            cell.fill = self.HEADER_FILL
            cell.font = self.HEADER_FONT
            cell.alignment = Alignment(horizontal="center")

        for row in rows:
            ws.append([row.get(h) for h in headers])

        for col in ws.columns:
            max_len = max((len(str(c.value or "")) for c in col), default=10)
            ws.column_dimensions[col[0].column_letter].width = min(40, max(12, max_len + 3))

    def generate_workbook_bytes(self) -> bytes:
        """Assemble all executive analytics sheets into an XLSX byte stream."""
        wb = openpyxl.Workbook()
        default_ws = wb.active
        default_ws.title = "Executive KPIs"

        analytics = AnalyticsService(self.db)
        kpis = analytics.get_dashboard_kpis().model_dump()
        default_ws.append(["Metric", "Value"])
        for cell in default_ws[1]:
            cell.fill = self.HEADER_FILL
            cell.font = self.HEADER_FONT
        for key, val in kpis.items():
            default_ws.append([key.replace("_", " ").title(), float(val) if hasattr(val, "__float__") else val])
        default_ws.column_dimensions["A"].width = 32
        default_ws.column_dimensions["B"].width = 20

        self._write_sheet(
            wb,
            "Reorder Plan",
            [r.model_dump() for r in analytics.get_reorder_suggestions()],
        )
        self._write_sheet(
            wb,
            "Valuation FIFO vs WAC",
            [v.model_dump() for v in analytics.get_valuation_comparison()],
        )
        self._write_sheet(
            wb,
            "ABC-XYZ Matrix",
            ABCXYZAnalyzer(self.db).analyze().get("items", []),
        )
        self._write_sheet(
            wb,
            "Inventory Aging",
            InventoryAgingAnalyzer(self.db).analyze().get("items", []),
        )
        self._write_sheet(
            wb,
            "Supplier Scorecard",
            SupplierScorecardEngine(self.db).generate_scorecards(),
        )

        buf = io.BytesIO()
        wb.save(buf)
        return buf.getvalue()
