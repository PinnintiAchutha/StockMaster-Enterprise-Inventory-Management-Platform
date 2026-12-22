"""Inventory, Stock Movements, Adjustments, Reconciliations, Transfers, Batches, and Serials."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from stockmaster.api.deps import require_permission
from stockmaster.core.pagination import PaginatedResponse, PaginationParams
from stockmaster.db.session import get_db
from stockmaster.models.inventory import InventoryItem, StockMovement
from stockmaster.models.user import User
from stockmaster.repositories.inventory_repo import (
    InventoryRepository,
    ProductBatchRepository,
    SerialNumberRepository,
    StockAdjustmentRepository,
    StockMovementRepository,
    StockReconciliationRepository,
    StockTransferRepository,
)
from stockmaster.schemas.inventory import (
    InventoryItemResponse,
    ProductBatchCreate,
    ProductBatchResponse,
    SerialNumberCreate,
    SerialNumberResponse,
    StockAdjustmentCreate,
    StockAdjustmentResponse,
    StockMovementResponse,
    StockReconciliationCreate,
    StockReconciliationResponse,
    StockTransferCreate,
    StockTransferResponse,
)
from stockmaster.services.inventory_service import InventoryService

router = APIRouter(prefix="/inventory", tags=["Inventory"])


@router.get("", response_model=PaginatedResponse[InventoryItemResponse])
def list_inventory(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    warehouse_id: int | None = None,
    product_id: int | None = None,
    _actor: User = Depends(require_permission("inventory:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[InventoryItemResponse]:
    """List warehouse-level inventory balances."""
    filters = []
    if warehouse_id is not None:
        filters.append(InventoryItem.warehouse_id == warehouse_id)
    if product_id is not None:
        filters.append(InventoryItem.product_id == product_id)
    res = InventoryRepository(db).paginate(
        PaginationParams(page=page, page_size=page_size), filters=filters
    )
    return PaginatedResponse[InventoryItemResponse](
        items=[InventoryItemResponse.model_validate(i) for i in res.items],
        total=res.total,
        page=res.page,
        page_size=res.page_size,
        total_pages=res.total_pages,
    )


@router.get("/movements", response_model=PaginatedResponse[StockMovementResponse])
def list_stock_movements(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    product_id: int | None = None,
    warehouse_id: int | None = None,
    movement_type: str | None = None,
    _actor: User = Depends(require_permission("inventory:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[StockMovementResponse]:
    """List immutable stock movement ledger entries."""
    filters = []
    if product_id is not None:
        filters.append(StockMovement.product_id == product_id)
    if warehouse_id is not None:
        filters.append(StockMovement.warehouse_id == warehouse_id)
    if movement_type:
        filters.append(StockMovement.movement_type == movement_type)
    res = StockMovementRepository(db).paginate(
        PaginationParams(page=page, page_size=page_size), filters=filters
    )
    return PaginatedResponse[StockMovementResponse](
        items=[StockMovementResponse.model_validate(m) for m in res.items],
        total=res.total,
        page=res.page,
        page_size=res.page_size,
        total_pages=res.total_pages,
    )


@router.get("/adjustments", response_model=PaginatedResponse[StockAdjustmentResponse])
def list_adjustments(
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=200),
    _actor: User = Depends(require_permission("inventory:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[StockAdjustmentResponse]:
    """List stock adjustment history."""
    res = StockAdjustmentRepository(db).paginate(PaginationParams(page=page, page_size=page_size))
    return PaginatedResponse[StockAdjustmentResponse](
        items=[StockAdjustmentResponse.model_validate(a) for a in res.items],
        total=res.total,
        page=res.page,
        page_size=res.page_size,
        total_pages=res.total_pages,
    )


@router.post("/adjustments", response_model=StockAdjustmentResponse, status_code=201)
def create_adjustment(
    payload: StockAdjustmentCreate,
    actor: User = Depends(require_permission("inventory:adjust")),
    db: Session = Depends(get_db),
) -> StockAdjustmentResponse:
    """Apply an audited stock adjustment."""
    adj = InventoryService(db).adjust_stock(payload, actor=actor)
    return StockAdjustmentResponse.model_validate(adj)


@router.get("/reconciliations", response_model=PaginatedResponse[StockReconciliationResponse])
def list_reconciliations(
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=200),
    _actor: User = Depends(require_permission("inventory:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[StockReconciliationResponse]:
    """List stock reconciliation records."""
    res = StockReconciliationRepository(db).paginate(
        PaginationParams(page=page, page_size=page_size)
    )
    return PaginatedResponse[StockReconciliationResponse](
        items=[StockReconciliationResponse.model_validate(r) for r in res.items],
        total=res.total,
        page=res.page,
        page_size=res.page_size,
        total_pages=res.total_pages,
    )


@router.post("/reconciliations", response_model=StockReconciliationResponse, status_code=201)
def create_reconciliation(
    payload: StockReconciliationCreate,
    actor: User = Depends(require_permission("inventory:reconcile")),
    db: Session = Depends(get_db),
) -> StockReconciliationResponse:
    """Reconcile physical count against system stock."""
    recon = InventoryService(db).reconcile_stock(payload, actor=actor)
    return StockReconciliationResponse.model_validate(recon)


@router.get("/transfers", response_model=PaginatedResponse[StockTransferResponse])
def list_transfers(
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=200),
    _actor: User = Depends(require_permission("transfers:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[StockTransferResponse]:
    """List inter-warehouse stock transfers."""
    res = StockTransferRepository(db).paginate(PaginationParams(page=page, page_size=page_size))
    return PaginatedResponse[StockTransferResponse](
        items=[StockTransferResponse.model_validate(t) for t in res.items],
        total=res.total,
        page=res.page,
        page_size=res.page_size,
        total_pages=res.total_pages,
    )


@router.post("/transfers", response_model=StockTransferResponse, status_code=201)
def create_transfer(
    payload: StockTransferCreate,
    actor: User = Depends(require_permission("transfers:write")),
    db: Session = Depends(get_db),
) -> StockTransferResponse:
    """Create a pending inter-warehouse transfer."""
    return StockTransferResponse.model_validate(
        InventoryService(db).create_transfer(payload, actor=actor)
    )


@router.post("/transfers/{transfer_id}/approve", response_model=StockTransferResponse)
def approve_transfer(
    transfer_id: int,
    actor: User = Depends(require_permission("transfers:approve")),
    db: Session = Depends(get_db),
) -> StockTransferResponse:
    """Approve a pending transfer."""
    return StockTransferResponse.model_validate(
        InventoryService(db).approve_transfer(transfer_id, actor=actor)
    )


@router.post("/transfers/{transfer_id}/complete", response_model=StockTransferResponse)
def complete_transfer(
    transfer_id: int,
    actor: User = Depends(require_permission("transfers:approve")),
    db: Session = Depends(get_db),
) -> StockTransferResponse:
    """Complete an approved transfer and move stock between warehouses."""
    return StockTransferResponse.model_validate(
        InventoryService(db).complete_transfer(transfer_id, actor=actor)
    )


@router.post("/transfers/{transfer_id}/reject", response_model=StockTransferResponse)
def reject_transfer(
    transfer_id: int,
    actor: User = Depends(require_permission("transfers:approve")),
    db: Session = Depends(get_db),
) -> StockTransferResponse:
    """Reject a pending transfer."""
    return StockTransferResponse.model_validate(
        InventoryService(db).reject_transfer(transfer_id, actor=actor)
    )


@router.get("/batches", response_model=PaginatedResponse[ProductBatchResponse])
def list_batches(
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=200),
    _actor: User = Depends(require_permission("inventory:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[ProductBatchResponse]:
    """List product batches."""
    res = ProductBatchRepository(db).paginate(PaginationParams(page=page, page_size=page_size))
    return PaginatedResponse[ProductBatchResponse](
        items=[ProductBatchResponse.model_validate(b) for b in res.items],
        total=res.total,
        page=res.page,
        page_size=res.page_size,
        total_pages=res.total_pages,
    )


@router.get("/batches/expiring", response_model=list[ProductBatchResponse])
def list_expiring_batches(
    days: int = Query(30, ge=1, le=365),
    _actor: User = Depends(require_permission("inventory:read")),
    db: Session = Depends(get_db),
) -> list[ProductBatchResponse]:
    """List active batches expiring within N days."""
    batches = ProductBatchRepository(db).list_expiring_within(days)
    return [ProductBatchResponse.model_validate(b) for b in batches]


@router.post("/batches", response_model=ProductBatchResponse, status_code=201)
def create_batch(
    payload: ProductBatchCreate,
    actor: User = Depends(require_permission("inventory:adjust")),
    db: Session = Depends(get_db),
) -> ProductBatchResponse:
    """Register a new product batch/lot."""
    return ProductBatchResponse.model_validate(
        InventoryService(db).create_batch(payload, actor=actor)
    )


@router.get("/serials", response_model=PaginatedResponse[SerialNumberResponse])
def list_serials(
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=200),
    _actor: User = Depends(require_permission("inventory:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[SerialNumberResponse]:
    """List serialized inventory items."""
    res = SerialNumberRepository(db).paginate(PaginationParams(page=page, page_size=page_size))
    return PaginatedResponse[SerialNumberResponse](
        items=[SerialNumberResponse.model_validate(s) for s in res.items],
        total=res.total,
        page=res.page,
        page_size=res.page_size,
        total_pages=res.total_pages,
    )


@router.post("/serials", response_model=SerialNumberResponse, status_code=201)
def create_serial(
    payload: SerialNumberCreate,
    _actor: User = Depends(require_permission("inventory:adjust")),
    db: Session = Depends(get_db),
) -> SerialNumberResponse:
    """Register a serialized inventory item."""
    return SerialNumberResponse.model_validate(InventoryService(db).register_serial(payload))
