"""Invoice management and PDF download endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from stockmaster.api.deps import require_permission
from stockmaster.core.pagination import PaginatedResponse, PaginationParams
from stockmaster.db.session import get_db
from stockmaster.models.invoice import Invoice
from stockmaster.models.user import User
from stockmaster.repositories.sales_repo import InvoiceRepository
from stockmaster.schemas.invoice import InvoiceResponse
from stockmaster.services.invoice_service import InvoiceService
from stockmaster.utils.pdf_invoice import render_invoice_pdf

router = APIRouter(prefix="/invoices", tags=["Invoices"])


@router.get("", response_model=PaginatedResponse[InvoiceResponse])
def list_invoices(
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=200),
    invoice_type: str | None = None,
    status: str | None = None,
    _actor: User = Depends(require_permission("invoices:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[InvoiceResponse]:
    """List and filter purchase and sales invoices."""
    filters = []
    if invoice_type:
        filters.append(Invoice.invoice_type == invoice_type)
    if status:
        filters.append(Invoice.status == status)
    res = InvoiceRepository(db).paginate(
        PaginationParams(page=page, page_size=page_size), filters=filters
    )
    return PaginatedResponse[InvoiceResponse](
        items=[InvoiceResponse.model_validate(inv) for inv in res.items],
        total=res.total,
        page=res.page,
        page_size=res.page_size,
        total_pages=res.total_pages,
    )


@router.post("/from-purchase/{po_id}", response_model=InvoiceResponse, status_code=201)
def create_purchase_invoice(
    po_id: int,
    actor: User = Depends(require_permission("invoices:write")),
    db: Session = Depends(get_db),
) -> InvoiceResponse:
    """Generate a purchase invoice from a PurchaseOrder."""
    inv = InvoiceService(db).generate_purchase_invoice(po_id, actor=actor)
    return InvoiceResponse.model_validate(inv)


@router.post("/from-sales/{so_id}", response_model=InvoiceResponse, status_code=201)
def create_sales_invoice(
    so_id: int,
    actor: User = Depends(require_permission("invoices:write")),
    db: Session = Depends(get_db),
) -> InvoiceResponse:
    """Generate a sales invoice from a SalesOrder."""
    inv = InvoiceService(db).generate_sales_invoice(so_id, actor=actor)
    return InvoiceResponse.model_validate(inv)


@router.get("/{invoice_id}", response_model=InvoiceResponse)
def get_invoice(
    invoice_id: int,
    _actor: User = Depends(require_permission("invoices:read")),
    db: Session = Depends(get_db),
) -> InvoiceResponse:
    """Fetch a single invoice by ID."""
    return InvoiceResponse.model_validate(InvoiceRepository(db).get_or_404(invoice_id))


@router.get("/{invoice_id}/pdf")
def download_invoice_pdf(
    invoice_id: int,
    _actor: User = Depends(require_permission("invoices:read")),
    db: Session = Depends(get_db),
) -> Response:
    """Render and download a professional PDF invoice."""
    inv = InvoiceRepository(db).get_or_404(invoice_id)
    pdf_bytes = render_invoice_pdf(inv)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={inv.invoice_number}.pdf"},
    )
