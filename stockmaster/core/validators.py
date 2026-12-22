"""Domain validation helpers for StockMaster."""

from __future__ import annotations

import re
from decimal import Decimal
from pathlib import Path

from stockmaster.core.exceptions import ValidationError

SKU_PATTERN = re.compile(r"^[A-Z0-9][A-Z0-9\-_]{2,49}$")
BARCODE_PATTERN = re.compile(r"^[A-Za-z0-9\-]{4,64}$")
CODE_PATTERN = re.compile(r"^[A-Z0-9][A-Z0-9\-_]{1,31}$")
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_PATTERN = re.compile(r"^[0-9+\-\s().]{6,25}$")
ALLOWED_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}


def validate_sku(sku: str) -> str:
    """Normalize and validate a product SKU code."""
    normalized = sku.strip().upper()
    if not SKU_PATTERN.match(normalized):
        raise ValidationError(
            "SKU must be 3-50 uppercase alphanumeric characters, hyphens, or underscores."
        )
    return normalized


def validate_barcode(barcode: str) -> str:
    """Validate a product barcode string."""
    cleaned = barcode.strip()
    if not BARCODE_PATTERN.match(cleaned):
        raise ValidationError("Barcode must be 4-64 alphanumeric or hyphen characters.")
    return cleaned


def validate_code(code: str, field_name: str = "Code") -> str:
    """Normalize and validate an entity code (warehouse, branch, category, etc.)."""
    normalized = code.strip().upper()
    if not CODE_PATTERN.match(normalized):
        raise ValidationError(
            f"{field_name} must be 2-32 uppercase alphanumeric characters, hyphens, or underscores."
        )
    return normalized


def validate_email(email: str) -> str:
    """Validate and normalize an email address."""
    cleaned = email.strip().lower()
    if not EMAIL_PATTERN.match(cleaned):
        raise ValidationError("Invalid email address format.")
    return cleaned


def validate_phone(phone: str) -> str:
    """Validate a phone number string."""
    cleaned = phone.strip()
    if not PHONE_PATTERN.match(cleaned):
        raise ValidationError("Invalid phone number format.")
    return cleaned


def validate_non_negative_decimal(value: Decimal | float | int, field_name: str) -> Decimal:
    """Ensure a numeric value is >= 0 and convert to Decimal."""
    dec = Decimal(str(value))
    if dec < Decimal("0"):
        raise ValidationError(f"{field_name} cannot be negative.")
    return dec


def validate_positive_decimal(value: Decimal | float | int, field_name: str) -> Decimal:
    """Ensure a numeric value is > 0 and convert to Decimal."""
    dec = Decimal(str(value))
    if dec <= Decimal("0"):
        raise ValidationError(f"{field_name} must be greater than zero.")
    return dec


def sanitize_upload_filename(filename: str) -> str:
    """Sanitize uploaded filename and verify allowed image extensions."""
    base_name = Path(filename).name
    ext = Path(base_name).suffix.lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise ValidationError(
            f"Unsupported file type '{ext}'. Allowed: {', '.join(sorted(ALLOWED_IMAGE_EXTENSIONS))}"
        )
    safe_stem = re.sub(r"[^A-Za-z0-9_\-]", "_", Path(base_name).stem)[:64]
    if not safe_stem:
        safe_stem = "upload"
    return f"{safe_stem}{ext}"
