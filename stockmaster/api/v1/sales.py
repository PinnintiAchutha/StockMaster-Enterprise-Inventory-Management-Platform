"""Sales Order, Goods Dispatch, Customer Payment, and Return endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from stockmaster.api.deps import require_permission
from stockmaster.core.pagination import PaginatedResponse, PaginationParams
from stockmaster.db.session import get_db
from stockmaster.models.sales import SalesOrder
from stockmaster.models.user import User
from stockmaster.repositories.sales_repo import (
    CustomerPaymentRepository,
    SalesOrderRepository,
    StockReturnRepository,
)
from stockmaster.schemas.sales import (
    CustomerPaymentCreate,
    CustomerPaymentResponse,
    GoodsDispatchCreate,
    GoodsDispatchResponse,
    SalesOrderCreate,
    SalesOrderResponse,
    StockReturnCreate,
    StockReturnResponse,
)
from stockmaster.services.sales_service import SalesService

router = APIRouter(prefix="/sales", tags=["Sales"])


@router.get("/orders", response_model=PaginatedResponse[SalesOrderResponse])
def list_sales_orders(
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=200),
    status: str | None = None,
    customer_id: int | None = None,
    _actor: User = Depends(require_permission("sales:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[SalesOrderResponse]:
    """List and filter sales orders."""
    filters = []
    if status:
        filters.append(SalesOrder.status == status)
    if customer_id is not None:
        filters.append(SalesOrder.customer_id == customer_id)
    res = SalesOrderRepository(db).paginate(
        PaginationParams(page=page, page_size=page_size), filters=filters
    )
    return PaginatedResponse[SalesOrderResponse](
        items=[SalesOrderResponse.model_validate(so) for so in res.items],
        total=res.total,
        page=res.page,
        page_size=res.page_size,
        total_pages=res.total_pages,
    )


@router.post("/orders", response_model=SalesOrderResponse, status_code=201)
def create_sales_order(
    payload: SalesOrderCreate,
    actor: User = Depends(require_permission("sales:write")),
    db: Session = Depends(get_db),
) -> SalesOrderResponse:
    """Create a new sales order and reserve stock."""
    return SalesOrderResponse.model_validate(
        SalesService(db).create_sales_order(payload, actor=actor)
    )


@router.get("/orders/{so_id}", response_model=SalesOrderResponse)
def get_sales_order(
    so_id: int,
    _actor: User = Depends(require_permission("sales:read")),
    db: Session = Depends(get_db),
) -> SalesOrderResponse:
    """Fetch a single sales order by ID."""
    return SalesOrderResponse.model_validate(SalesOrderRepository(db).get_or_404(so_id))


@router.post("/orders/{so_id}/dispatch", response_model=GoodsDispatchResponse, status_code=201)
def dispatch_sales_goods(
    so_id: int,
    payload: GoodsDispatchCreate,
    actor: User = Depends(require_permission("sales:dispatch")),
    db: Session = Depends(get_db),
) -> GoodsDispatchResponse:
    """Dispatch goods for a sales order and deduct stock."""
    return GoodsDispatchResponse.model_validate(
        SalesService(db).dispatch_goods(so_id, payload, actor=actor)
    )


@router.post("/orders/{so_id}/cancel", response_model=SalesOrderResponse)
def cancel_sales_order(
    so_id: int,
    actor: User = Depends(require_permission("sales:write")),
    db: Session = Depends(get_db),
) -> SalesOrderResponse:
    """Cancel an undispatched sales order and release reserved stock."""
    return SalesOrderResponse.model_validate(
        SalesService(db).cancel_sales_order(so_id, actor=actor)
    )


@router.get("/payments", response_model=PaginatedResponse[CustomerPaymentResponse])
def list_customer_payments(
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=200),
    _actor: User = Depends(require_permission("payments:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[CustomerPaymentResponse]:
    """List customer payment history."""
    res = CustomerPaymentRepository(db).paginate(PaginationParams(page=page, page_size=page_size))
    return PaginatedResponse[CustomerPaymentResponse](
        items=[CustomerPaymentResponse.model_validate(p) for p in res.items],
        total=res.total,
        page=res.page,
        page_size=res.page_size,
        total_pages=res.total_pages,
    )


@router.post("/payments", response_model=CustomerPaymentResponse, status_code=201)
def record_customer_payment(
    payload: CustomerPaymentCreate,
    actor: User = Depends(require_permission("payments:write")),
    db: Session = Depends(get_db),
) -> CustomerPaymentResponse:
    """Record a customer payment."""
    return CustomerPaymentResponse.model_validate(
        SalesService(db).record_customer_payment(payload, actor=actor)
    )


@router.get("/returns", response_model=PaginatedResponse[StockReturnResponse])
def list_returns(
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=200),
    _actor: User = Depends(require_permission("returns:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[StockReturnResponse]:
    """List customer and supplier stock returns."""
    res = StockReturnRepository(db).paginate(PaginationParams(page=page, page_size=page_size))
    return PaginatedResponse[StockReturnResponse](
        items=[StockReturnResponse.model_validate(r) for r in res.items],
        total=res.total,
        page=res.page,
        page_size=res.page_size,
        total_pages=res.total_pages,
    )


@router.post("/returns", response_model=StockReturnResponse, status_code=201)
def create_return(
    payload: StockReturnCreate,
    actor: User = Depends(require_permission("returns:write")),
    db: Session = Depends(get_db),
) -> StockReturnResponse:
    """Process a customer or supplier return."""
    return StockReturnResponse.model_validate(SalesService(db).process_return(payload, actor=actor))
