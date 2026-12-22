"""Unit tests for security, pagination, and domain validators."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

import pytest

from stockmaster.core.exceptions import AuthenticationError, ValidationError
from stockmaster.core.pagination import PaginatedResponse, PaginationParams
from stockmaster.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    validate_password_strength,
    verify_password,
)
from stockmaster.core.validators import (
    sanitize_upload_filename,
    validate_barcode,
    validate_code,
    validate_email,
    validate_non_negative_decimal,
    validate_phone,
    validate_positive_decimal,
    validate_sku,
)


def test_password_hashing_and_verification() -> None:
    """Verify bcrypt hashing and verification roundtrip."""
    raw = "Enterprise#2026"
    hashed = hash_password(raw)
    assert hashed != raw
    assert verify_password(raw, hashed) is True
    assert verify_password("WrongPass#1", hashed) is False


def test_password_strength_validation() -> None:
    """Verify weak passwords are rejected with ValidationError."""
    validate_password_strength("StrongPass#2026")
    for weak in ("short", "alllowercase1!", "ALLUPPERCASE1!", "NoDigitsHere!", "NoSpecial123"):
        with pytest.raises(ValidationError):
            validate_password_strength(weak)


def test_jwt_access_and_refresh_tokens() -> None:
    """Verify JWT creation, decoding, and type enforcement."""
    access = create_access_token(42, role="inventory_manager", permissions=["products:read"], branch_id=3)
    payload = decode_token(access, expected_type="access")
    assert payload["sub"] == "42"
    assert payload["role"] == "inventory_manager"
    assert payload["branch_id"] == 3

    refresh = create_refresh_token(42)
    r_payload = decode_token(refresh, expected_type="refresh")
    assert r_payload["sub"] == "42"

    with pytest.raises(AuthenticationError):
        decode_token(refresh, expected_type="access")

    expired = create_access_token(42, role="employee", expires_delta=timedelta(seconds=-5))
    with pytest.raises(AuthenticationError):
        decode_token(expired, expected_type="access")


def test_pagination_params_and_response() -> None:
    """Verify pagination offset and total_pages calculations."""
    params = PaginationParams(page=3, page_size=20)
    assert params.offset == 40

    resp = PaginatedResponse.create(items=["a", "b"], total=45, page=3, page_size=20)
    assert resp.total_pages == 3
    assert resp.items == ["a", "b"]


def test_domain_validators() -> None:
    """Verify SKU, barcode, code, email, phone, decimal, and filename validators."""
    assert validate_sku(" sku-100 ") == "SKU-100"
    assert validate_barcode("8901234567890") == "8901234567890"
    assert validate_code("wh-01", "Warehouse Code") == "WH-01"
    assert validate_email("Admin@StockMaster.Local") == "admin@stockmaster.local"
    assert validate_phone("+1 (555) 123-4567") == "+1 (555) 123-4567"
    assert validate_non_negative_decimal(0, "Discount") == Decimal("0")
    assert validate_positive_decimal(12.5, "Price") == Decimal("12.5")
    assert sanitize_upload_filename("../../evil/my photo.png") == "my_photo.png"

    with pytest.raises(ValidationError):
        validate_sku("a")
    with pytest.raises(ValidationError):
        sanitize_upload_filename("malware.exe")
