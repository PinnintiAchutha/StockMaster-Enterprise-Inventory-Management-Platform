"""Authentication service handling login, lockout, JWT issuance, and password changes."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from stockmaster.core.config import get_settings
from stockmaster.core.constants import AuditAction
from stockmaster.core.exceptions import AuthenticationError
from stockmaster.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    validate_password_strength,
    verify_password,
)
from stockmaster.models.user import User
from stockmaster.repositories.user_repo import UserRepository
from stockmaster.schemas.auth import TokenResponse, UserProfileResponse
from stockmaster.services.audit_service import AuditService


class AuthService:
    """Handles local authentication, lockout enforcement, and token lifecycle."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.user_repo = UserRepository(db)
        self.audit = AuditService(db)
        self.settings = get_settings()

    def build_profile(self, user: User) -> UserProfileResponse:
        """Build a UserProfileResponse with resolved role permissions."""
        perms = user.role.permission_codes if user.role else []
        return UserProfileResponse(
            id=user.id,
            username=user.username,
            email=user.email,
            full_name=user.full_name,
            role_name=user.role.name if user.role else "employee",
            branch_id=user.branch_id,
            is_superuser=user.is_superuser,
            permissions=perms,
            last_login_at=user.last_login_at,
        )

    def login(
        self,
        username: str,
        password: str,
        *,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> TokenResponse:
        """Authenticate user, enforce lockout policy, and issue JWT tokens."""
        user = self.user_repo.get_by_username(username)
        if user is None:
            self.audit.record_login(
                username=username,
                success=False,
                failure_reason="User not found",
                ip_address=ip_address,
                user_agent=user_agent,
            )
            self.db.commit()
            raise AuthenticationError("Invalid username or password.")

        if not user.is_active:
            self.audit.record_login(
                username=username,
                user_id=user.id,
                success=False,
                failure_reason="Account disabled",
                ip_address=ip_address,
                user_agent=user_agent,
            )
            self.db.commit()
            raise AuthenticationError("Account is disabled. Contact administrator.")

        if user.is_locked:
            self.audit.record_login(
                username=username,
                user_id=user.id,
                success=False,
                failure_reason="Account locked",
                ip_address=ip_address,
                user_agent=user_agent,
            )
            self.db.commit()
            raise AuthenticationError("Account is temporarily locked due to failed login attempts.")

        if not verify_password(password, user.password_hash):
            user.failed_login_attempts += 1
            if user.failed_login_attempts >= self.settings.max_failed_login_attempts:
                user.locked_until = datetime.now(UTC) + timedelta(
                    minutes=self.settings.lockout_duration_minutes
                )
            self.audit.record_login(
                username=username,
                user_id=user.id,
                success=False,
                failure_reason="Invalid password",
                ip_address=ip_address,
                user_agent=user_agent,
            )
            self.audit.log_action(
                action=AuditAction.FAILED_LOGIN.value,
                entity_type="user",
                entity_id=user.id,
                user_id=user.id,
                username=user.username,
                ip_address=ip_address,
            )
            self.db.commit()
            raise AuthenticationError("Invalid username or password.")

        user.failed_login_attempts = 0
        user.locked_until = None
        user.last_login_at = datetime.now(UTC)
        user.last_login_ip = ip_address

        self.audit.record_login(
            username=user.username,
            user_id=user.id,
            success=True,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        self.audit.log_action(
            action=AuditAction.LOGIN.value,
            entity_type="user",
            entity_id=user.id,
            user_id=user.id,
            username=user.username,
            ip_address=ip_address,
        )
        self.db.commit()

        profile = self.build_profile(user)
        access_token = create_access_token(
            user.id,
            role=profile.role_name,
            permissions=profile.permissions,
            branch_id=user.branch_id,
        )
        refresh_token = create_refresh_token(user.id)

        return TokenResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            expires_in_minutes=self.settings.access_token_expire_minutes,
            user=profile,
        )

    def refresh(self, refresh_token: str) -> TokenResponse:
        """Issue a fresh access token from a valid refresh token."""
        payload = decode_token(refresh_token, expected_type="refresh")
        user_id = int(payload["sub"])
        user = self.user_repo.get(user_id)
        if user is None or not user.is_active:
            raise AuthenticationError("User account is unavailable.")

        profile = self.build_profile(user)
        new_access = create_access_token(
            user.id,
            role=profile.role_name,
            permissions=profile.permissions,
            branch_id=user.branch_id,
        )
        new_refresh = create_refresh_token(user.id)
        return TokenResponse(
            access_token=new_access,
            refresh_token=new_refresh,
            expires_in_minutes=self.settings.access_token_expire_minutes,
            user=profile,
        )

    def change_password(self, user: User, current_password: str, new_password: str) -> None:
        """Verify current password, validate strength, and update password hash."""
        if not verify_password(current_password, user.password_hash):
            raise AuthenticationError("Current password is incorrect.")
        validate_password_strength(new_password)
        user.password_hash = hash_password(new_password)
        user.must_change_password = False
        self.audit.log_action(
            action=AuditAction.UPDATE.value,
            entity_type="user",
            entity_id=user.id,
            user_id=user.id,
            username=user.username,
            new_values={"password_changed": True},
        )
        self.db.commit()
