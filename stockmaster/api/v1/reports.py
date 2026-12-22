"""Enterprise reporting and export endpoints."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from stockmaster.api.deps import require_permission
from stockmaster.core.pagination import PaginatedResponse, PaginationParams
from stockmaster.db.session import get_db
from stockmaster.models.user import User
from stockmaster.repositories.audit_repo import ReportExecutionRepository
from stockmaster.schemas.analytics import ReportRequest
from stockmaster.services.reporting_service import SUPPORTED_REPORTS, ReportingService

router = APIRouter(prefix="/reports", tags=["Reports"])


class ReportExecutionResponse(BaseModel):
    """Report execution history entry."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    report_type: str
    export_format: str
    row_count: int
    file_path: str | None = None
    generated_at: datetime


@router.get("/types")
def list_report_types(
    _actor: User = Depends(require_permission("reports:read")),
) -> dict[str, list[str]]:
    """List all supported enterprise report types."""
    return {"report_types": sorted(SUPPORTED_REPORTS)}


@router.post("/generate")
def generate_report(
    payload: ReportRequest,
    actor: User = Depends(require_permission("reports:export")),
    db: Session = Depends(get_db),
) -> Response:
    """Generate and export an enterprise report in JSON, CSV, XLSX, or PDF format."""
    data, media_type, filename = ReportingService(db).export_report(
        payload.report_type,
        payload.export_format,
        start_date=payload.start_date,
        end_date=payload.end_date,
        warehouse_id=payload.warehouse_id,
        actor=actor,
    )
    return Response(
        content=data,
        media_type=media_type,
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


@router.get("/preview/{report_type}")
def preview_report(
    report_type: str,
    warehouse_id: int | None = None,
    _actor: User = Depends(require_permission("reports:read")),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    """Preview report rows as JSON."""
    return ReportingService(db).build_report_rows(report_type, warehouse_id=warehouse_id)


@router.get("/history", response_model=PaginatedResponse[ReportExecutionResponse])
def list_report_history(
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=200),
    _actor: User = Depends(require_permission("reports:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[ReportExecutionResponse]:
    """List report execution history."""
    res = ReportExecutionRepository(db).paginate(PaginationParams(page=page, page_size=page_size))
    return PaginatedResponse[ReportExecutionResponse](
        items=[ReportExecutionResponse.model_validate(r) for r in res.items],
        total=res.total,
        page=res.page,
        page_size=res.page_size,
        total_pages=res.total_pages,
    )
