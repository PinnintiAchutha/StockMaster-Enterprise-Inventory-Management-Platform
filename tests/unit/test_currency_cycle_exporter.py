"""Unit tests for CurrencyConverter, CycleCountPlanner, and ExecutiveWorkbookExporter."""

from __future__ import annotations

import io
from decimal import Decimal

import openpyxl
import pytest
from sqlalchemy.orm import Session

from stockmaster.core.exceptions import ValidationError
from stockmaster.db.seed import seed_sample_data
from stockmaster.services.currency_service import CurrencyConverter
from stockmaster.services.cycle_count_service import CycleCountPlanner
from stockmaster.services.exporters.excel_workbook import ExecutiveWorkbookExporter


def test_currency_converter() -> None:
    """Verify multi-currency conversions and invalid currency/rate guards."""
    conv = CurrencyConverter(custom_rates_to_usd={"CHF": Decimal("1.1200")})
    assert "CHF" in conv.supported_currencies()
    assert conv.convert(100, "USD", "USD") == Decimal("100.00")
    eur_to_gbp = conv.convert(100, "EUR", "GBP")
    assert eur_to_gbp > Decimal("0.00")

    with pytest.raises(ValidationError):
        conv.convert(10, "XYZ", "USD")
    with pytest.raises(ValidationError):
        CurrencyConverter(custom_rates_to_usd={"BAD": Decimal("-1")})


def test_cycle_count_planner_and_executive_workbook(db_session: Session) -> None:
    """Verify ABC-based cycle count scheduling and multi-sheet Excel workbook export."""
    seed_sample_data(db_session)

    schedule = CycleCountPlanner(db_session).build_count_schedule()
    assert len(schedule) >= 1
    assert schedule[0]["priority"] in {"high", "medium", "low"}

    xlsx_bytes = ExecutiveWorkbookExporter(db_session).generate_workbook_bytes()
    wb = openpyxl.load_workbook(io.BytesIO(xlsx_bytes))
    assert "Executive KPIs" in wb.sheetnames
    assert "Reorder Plan" in wb.sheetnames
    assert "ABC-XYZ Matrix" in wb.sheetnames
    assert "Supplier Scorecard" in wb.sheetnames
