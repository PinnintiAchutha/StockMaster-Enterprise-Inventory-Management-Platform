"""Executive Operations Pack and RBAC Security Compliance API endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from stockmaster.api.deps import require_permission
from stockmaster.db.session import get_db
from stockmaster.models.user import User
from stockmaster.services.reporting.executive_pack_service import ExecutivePackService
from stockmaster.services.security.rbac_audit_analyzer import RBACComplianceAnalyzer

router = APIRouter(prefix="/executive", tags=["Executive Pack & Security Compliance"])


@router.get("/summary")
def get_executive_summary(
    _actor: User = Depends(require_permission("reports:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Return cross-module executive operational KPIs."""
    return ExecutivePackService(db).build_summary_payload()


@router.post("/export-xlsx")
def export_executive_excel_pack(
    _actor: User = Depends(require_permission("reports:read")),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    """Generate a multi-sheet executive operations Excel pack on local disk."""
    path = ExecutivePackService(db).export_excel_pack()
    return {"file_path": str(path)}


@router.get("/security-posture")
def get_security_posture(
    failed_window_hours: int = Query(default=24, ge=1, le=720),
    dormant_days: int = Query(default=90, ge=1, le=365),
    _actor: User = Depends(require_permission("admin:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Analyze RBAC permissions, failed login bursts, and dormant privileged accounts."""
    return RBACComplianceAnalyzer(db).analyze_security_posture(
        failed_window_hours=failed_window_hours, dormant_days=dormant_days
    )
