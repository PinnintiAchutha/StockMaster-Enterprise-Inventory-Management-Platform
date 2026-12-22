"""Employee Activity Monitoring & Anomaly Detection Service."""

from __future__ import annotations

from collections import defaultdict
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from stockmaster.models import AuditLog, LoginHistory, User


class EmployeeActivityService:
    """Aggregates employee actions, logins, and flags operational anomalies."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_activity_summary(self, *, lookback_days: int = 30) -> list[dict[str, Any]]:
        """Compute per-employee activity metrics over the specified lookback window."""
        cutoff = datetime.now(UTC) - timedelta(days=lookback_days)
        users = list(self.db.execute(select(User).where(User.is_deleted.is_(False))).scalars().all())
        logs = list(
            self.db.execute(select(AuditLog).where(AuditLog.occurred_at >= cutoff)).scalars().all()
        )
        logins = list(
            self.db.execute(select(LoginHistory).where(LoginHistory.attempted_at >= cutoff))
            .scalars()
            .all()
        )

        actions_by_user: dict[int, int] = defaultdict(int)
        adjustments_by_user: dict[int, int] = defaultdict(int)
        deletes_by_user: dict[int, int] = defaultdict(int)
        for log in logs:
            if log.user_id is None:
                continue
            actions_by_user[log.user_id] += 1
            if log.entity_type == "stock_adjustment":
                adjustments_by_user[log.user_id] += 1
            if log.action == "delete":
                deletes_by_user[log.user_id] += 1

        success_logins: dict[str, int] = defaultdict(int)
        failed_logins: dict[str, int] = defaultdict(int)
        for lh in logins:
            if lh.success:
                success_logins[lh.username] += 1
            else:
                failed_logins[lh.username] += 1

        summary: list[dict[str, Any]] = []
        for u in users:
            total_actions = actions_by_user.get(u.id, 0)
            adj_count = adjustments_by_user.get(u.id, 0)
            del_count = deletes_by_user.get(u.id, 0)
            f_logins = failed_logins.get(u.username, 0)

            risk_flags: list[str] = []
            if f_logins >= 3:
                risk_flags.append("high_failed_logins")
            if adj_count >= 10:
                risk_flags.append("frequent_stock_adjustments")
            if del_count >= 5:
                risk_flags.append("high_deletion_volume")

            summary.append(
                {
                    "user_id": u.id,
                    "username": u.username,
                    "full_name": u.full_name,
                    "role": u.role.name if u.role else "employee",
                    "total_actions": total_actions,
                    "stock_adjustments": adj_count,
                    "deletions": del_count,
                    "successful_logins": success_logins.get(u.username, 0),
                    "failed_logins": f_logins,
                    "risk_flags": risk_flags,
                    "last_login_at": u.last_login_at.isoformat() if u.last_login_at else None,
                }
            )

        summary.sort(key=lambda x: x["total_actions"], reverse=True)
        return summary
