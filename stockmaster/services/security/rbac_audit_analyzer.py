"""Enterprise Security & RBAC Compliance Analyzer (100% offline)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from stockmaster.models.audit import AuditLog, LoginHistory
from stockmaster.models.role import Role
from stockmaster.models.user import User


class RBACComplianceAnalyzer:
    """Audit RBAC role assignments, failed login bursts, and dormant privileged accounts."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def analyze_security_posture(
        self, failed_window_hours: int = 24, dormant_days: int = 90
    ) -> dict[str, Any]:
        """Return a structured security compliance report from local audit tables."""
        now = datetime.now(UTC)
        failed_since = now - timedelta(hours=failed_window_hours)
        dormant_cutoff = now - timedelta(days=dormant_days)

        failed_attempts = int(
            self.db.scalar(
                select(func.count(LoginHistory.id)).where(
                    LoginHistory.success.is_(False),
                    LoginHistory.attempted_at >= failed_since,
                )
            )
            or 0
        )

        burst_rows = self.db.execute(
            select(LoginHistory.username, func.count(LoginHistory.id).label("cnt"))
            .where(LoginHistory.success.is_(False), LoginHistory.attempted_at >= failed_since)
            .group_by(LoginHistory.username)
            .having(func.count(LoginHistory.id) >= 3)
        ).all()
        failed_bursts = [{"username": r[0], "failed_count": int(r[1])} for r in burst_rows]

        users = list(self.db.scalars(select(User).where(User.is_active.is_(True))).all())
        dormant_privileged: list[dict[str, Any]] = []
        for u in users:
            role_name = u.role.name if u.role else ""
            if role_name in {"Super Admin", "Administrator"} and (
                u.last_login_at is None or u.last_login_at.replace(tzinfo=UTC) < dormant_cutoff
            ):
                dormant_privileged.append({"user_id": u.id, "username": u.username, "role": role_name})

        roles = list(self.db.scalars(select(Role)).all())
        role_matrix = [
            {
                "role_name": r.name,
                "permission_count": len(r.permission_codes),
            }
            for r in roles
        ]

        total_audit_events = int(self.db.scalar(select(func.count(AuditLog.id))) or 0)

        risk_score = min(100, failed_attempts * 5 + len(failed_bursts) * 20 + len(dormant_privileged) * 10)
        return {
            "analyzed_at": now.isoformat(),
            "failed_logins_window": failed_attempts,
            "failed_login_bursts": failed_bursts,
            "dormant_privileged_accounts": dormant_privileged,
            "role_permission_matrix": role_matrix,
            "total_audit_events": total_audit_events,
            "security_risk_score": risk_score,
            "posture_status": "healthy" if risk_score < 30 else ("elevated" if risk_score < 70 else "critical"),
        }
