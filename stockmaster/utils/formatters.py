"""Formatting and display helper utilities."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal


def format_currency(amount: Decimal | float | int, currency: str = "USD") -> str:
    """Format a monetary amount with currency prefix."""
    symbol_map = {"USD": "$", "EUR": "€", "GBP": "£", "INR": "₹"}
    symbol = symbol_map.get(currency.upper(), f"{currency.upper()} ")
    return f"{symbol}{float(amount):,.2f}"


def format_date(value: date | datetime | None) -> str:
    """Format a date or datetime safely."""
    if value is None:
        return "—"
    return value.strftime("%Y-%m-%d")


def format_percent(value: float | Decimal) -> str:
    """Format a percentage to 2 decimal places."""
    return f"{float(value):.2f}%"
