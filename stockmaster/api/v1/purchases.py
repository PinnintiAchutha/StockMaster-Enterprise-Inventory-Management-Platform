"""Purchase Order, Goods Receiving, and Supplier Payment endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from stockmaster.api.deps import require_permission
from stockmaster.core.pagination import PaginatedResponse, PaginationParams
from stockmaster.db.session import get_db
from stockmaster.models.purchase import PurchaseOrder
from stockmaster.models.user import User
from stockmaster.repositories.purchase_repo import (
    PurchaseOrderRepository,
    SupplierPaymentRepository,
)
from stockmaster.schemas.purchase import (
    GoodsReceiptCreate,
    GoodsReceiptResponse,
    PurchaseOrderCreate,
    PurchaseOrderResponse,
    SupplierPaymentCreate,
    SupplierPaymentResponse,
)
from stockmaster.services.purchase_service import PurchaseService

router = APIRouter(prefix="/purchases", tags=["Purchases"])


@router.get("/orders", response_model=PaginatedResponse[PurchaseOrderResponse])
def list_purchase_orders(
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=200),
    status: str | None = None,
    supplier_id: int | None = None,
    _actor: User = Depends(require_permission("purchases:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[PurchaseOrderResponse]:
    """List and filter purchase orders."""
    filters = []
    if status:
        filters.append(PurchaseOrder.status == status)
    if supplier_id is not None:
        filters.append(PurchaseOrder.supplier_id == supplier_id)
    res = PurchaseOrderRepository(db).paginate(
        PaginationParams(page=page, page_size=page_size), filters=filters
    )
    return PaginatedResponse[PurchaseOrderResponse](
        items=[PurchaseOrderResponse.model_validate(po) for po in res.items],
        total=res.total,
        page=res.page,
        page_size=res.page_size,
        total_pages=res.total_pages,
    )


@router.post("/orders", response_model=PurchaseOrderResponse, status_code=201)
def create_purchase_order(
    payload: PurchaseOrderCreate,
    actor: User = Depends(require_permission("purchases:write")),
    db: Session = Depends(get_db),
) -> PurchaseOrderResponse:
    """Create a new purchase order."""
    return PurchaseOrderResponse.model_validate(
        PurchaseService(db).create_purchase_order(payload, actor=actor)
    )


@router.get("/orders/{po_id}", response_model=PurchaseOrderResponse)
def get_purchase_order(
    po_id: int,
    _actor: User = Depends(require_permission("purchases:read")),
    db: Session = Depends(get_db),
) -> PurchaseOrderResponse:
    """Fetch a single purchase order by ID."""
    return PurchaseOrderResponse.model_validate(PurchaseOrderRepository(db).get_or_404(po_id))


@router.post("/orders/{po_id}/approve", response_model=PurchaseOrderResponse)
def approve_purchase_order(
    po_id: int,
    actor: User = Depends(require_permission("purchases:approve")),
    db: Session = Depends(get_db),
) -> PurchaseOrderResponse:
    """Approve a submitted purchase order."""
    return PurchaseOrderResponse.model_validate(
        PurchaseService(db).approve_purchase_order(po_id, actor=actor)
    )


@router.post("/orders/{po_id}/receive", response_model=GoodsReceiptResponse, status_code=201)
def receive_purchase_goods(
    po_id: int,
    payload: GoodsReceiptCreate,
    actor: User = Depends(require_permission("purchases:receive")),
    db: Session = Depends(get_db),
) -> GoodsReceiptResponse:
    """Receive purchased goods into warehouse inventory."""
    return GoodsReceiptResponse.model_validate(
        PurchaseService(db).receive_goods(po_id, payload, actor=actor)
    )


@router.post("/orders/{po_id}/cancel", response_model=PurchaseOrderResponse)
def cancel_purchase_order(
    po_id: int,
    actor: User = Depends(require_permission("purchases:write")),
    db: Session = Depends(get_db),
) -> PurchaseOrderResponse:
    """Cancel an unreceived purchase order."""
    return PurchaseOrderResponse.model_validate(
        PurchaseService(db).cancel_purchase_order(po_id, actor=actor)
    )


@router.get("/payments", response_model=PaginatedResponse[SupplierPaymentResponse])
def list_supplier_payments(
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=200),
    _actor: User = Depends(require_permission("payments:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[SupplierPaymentResponse]:
    """List supplier payment history."""
    res = SupplierPaymentRepository(db).paginate(PaginationParams(page=page, page_size=page_size))
    return PaginatedResponse[SupplierPaymentResponse](
        items=[SupplierPaymentResponse.model_validate(p) for p in res.items],
        total=res.total,
        page=res.page,
        page_size=res.page_size,
        total_pages=res.total_pages,
    )


@router.post("/payments", response_model=SupplierPaymentResponse, status_code=201)
def record_supplier_payment(
    payload: SupplierPaymentCreate,
    actor: User = Depends(require_permission("payments:write")),
    db: Session = Depends(get_db),
) -> SupplierPaymentResponse:
    """Record a payment to a supplier."""
    return SupplierPaymentResponse.model_validate(
        PurchaseService(db).record_supplier_payment(payload, actor=actor)
    )
