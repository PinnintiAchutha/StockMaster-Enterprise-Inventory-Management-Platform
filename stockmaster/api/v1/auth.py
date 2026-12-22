"""Authentication and session endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from stockmaster.api.deps import get_current_user
from stockmaster.db.session import get_db
from stockmaster.models.user import User
from stockmaster.schemas.auth import (
    ChangePasswordRequest,
    LoginRequest,
    RefreshTokenRequest,
    TokenResponse,
    UserProfileResponse,
)
from stockmaster.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/login", response_model=TokenResponse)
def login(
    payload: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Authenticate user credentials and return JWT access/refresh tokens."""
    ip = request.client.host if request.client else None
    ua = request.headers.get("user-agent")
    return AuthService(db).login(payload.username, payload.password, ip_address=ip, user_agent=ua)


@router.post("/refresh", response_model=TokenResponse)
def refresh_token(payload: RefreshTokenRequest, db: Session = Depends(get_db)) -> TokenResponse:
    """Exchange a valid refresh token for a new access/refresh token pair."""
    return AuthService(db).refresh(payload.refresh_token)


@router.get("/me", response_model=UserProfileResponse)
def get_me(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserProfileResponse:
    """Return the authenticated user's profile and permissions."""
    return AuthService(db).build_profile(current_user)


@router.post("/change-password")
def change_password(
    payload: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    """Change the authenticated user's password."""
    AuthService(db).change_password(current_user, payload.current_password, payload.new_password)
    return {"message": "Password updated successfully."}
