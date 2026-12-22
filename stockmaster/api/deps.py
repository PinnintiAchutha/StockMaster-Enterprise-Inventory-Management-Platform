"""FastAPI dependency injection for authentication, RBAC permissions, and DB sessions."""

from __future__ import annotations

from collections.abc import Callable

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from stockmaster.core.exceptions import AuthenticationError, AuthorizationError
from stockmaster.core.security import decode_token
from stockmaster.db.session import get_db
from stockmaster.models.user import User
from stockmaster.repositories.user_repo import UserRepository

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Resolve and validate the currently authenticated user from JWT Bearer token."""
    if credentials is None or not credentials.credentials:
        raise AuthenticationError("Authentication credentials were not provided.")

    payload = decode_token(credentials.credentials, expected_type="access")
    user_id = int(payload["sub"])
    user = UserRepository(db).get(user_id)
    if user is None or not user.is_active:
        raise AuthenticationError("User account is inactive or no longer exists.")
    if user.is_locked:
        raise AuthenticationError("User account is locked.")
    return user


def require_permission(permission_code: str) -> Callable[[User], User]:
    """Dependency factory enforcing granular RBAC permission checks."""

    def _checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.is_superuser:
            return current_user
        granted = current_user.role.permission_codes if current_user.role else []
        if permission_code not in granted:
            raise AuthorizationError(
                f"Missing required permission: '{permission_code}'.",
                details={"required_permission": permission_code},
            )
        return current_user

    return _checker


def require_roles(*role_names: str) -> Callable[[User], User]:
    """Dependency factory enforcing role membership."""

    def _checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.is_superuser:
            return current_user
        role_name = current_user.role.name if current_user.role else ""
        if role_name not in role_names:
            raise AuthorizationError(
                f"Role '{role_name}' is not authorized for this operation.",
                details={"allowed_roles": list(role_names)},
            )
        return current_user

    return _checker
