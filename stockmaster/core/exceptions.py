"""Domain-specific exception hierarchy for StockMaster."""

from __future__ import annotations

from typing import Any


class StockMasterError(Exception):
    """Base exception for all StockMaster application errors."""

    status_code: int = 500
    error_code: str = "INTERNAL_ERROR"

    def __init__(
        self,
        message: str,
        *,
        error_code: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        if error_code is not None:
            self.error_code = error_code
        self.details = details or {}


class NotFoundError(StockMasterError):
    """Raised when a requested resource does not exist."""

    status_code = 404
    error_code = "NOT_FOUND"


class ConflictError(StockMasterError):
    """Raised when an operation violates a uniqueness or state constraint."""

    status_code = 409
    error_code = "CONFLICT"


class ValidationError(StockMasterError):
    """Raised when input or domain validation fails."""

    status_code = 422
    error_code = "VALIDATION_ERROR"


class AuthenticationError(StockMasterError):
    """Raised when authentication credentials are invalid or expired."""

    status_code = 401
    error_code = "AUTHENTICATION_ERROR"


class AuthorizationError(StockMasterError):
    """Raised when a user lacks permission for an action."""

    status_code = 403
    error_code = "AUTHORIZATION_ERROR"


class InsufficientStockError(StockMasterError):
    """Raised when available inventory is insufficient for dispatch or transfer."""

    status_code = 400
    error_code = "INSUFFICIENT_STOCK"


class BusinessRuleError(StockMasterError):
    """Raised when a domain business rule is violated."""

    status_code = 400
    error_code = "BUSINESS_RULE_ERROR"
