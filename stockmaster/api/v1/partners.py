"""Supplier and Customer endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from stockmaster.api.deps import require_permission
from stockmaster.core.pagination import PaginatedResponse, PaginationParams
from stockmaster.db.session import get_db
from stockmaster.models.user import User
from stockmaster.repositories.partner_repo import CustomerRepository, SupplierRepository
from stockmaster.schemas.partner import (
    CustomerCreate,
    CustomerResponse,
    CustomerUpdate,
    SupplierCreate,
    SupplierResponse,
    SupplierUpdate,
)
from stockmaster.services.partner_service import CustomerService, SupplierService

router = APIRouter(tags=["Partners"])


@router.get("/suppliers", response_model=PaginatedResponse[SupplierResponse])
def list_suppliers(
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=200),
    query: str | None = None,
    is_active: bool | None = None,
    _actor: User = Depends(require_permission("suppliers:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[SupplierResponse]:
    """List and search suppliers."""
    res = SupplierService(db).search_suppliers(
        PaginationParams(page=page, page_size=page_size), query=query, is_active=is_active
    )
    return PaginatedResponse[SupplierResponse](
        items=[SupplierResponse.model_validate(s) for s in res.items],
        total=res.total,
        page=res.page,
        page_size=res.page_size,
        total_pages=res.total_pages,
    )


@router.post("/suppliers", response_model=SupplierResponse, status_code=201)
def create_supplier(
    payload: SupplierCreate,
    _actor: User = Depends(require_permission("suppliers:write")),
    db: Session = Depends(get_db),
) -> SupplierResponse:
    """Create a new supplier."""
    return SupplierResponse.model_validate(SupplierService(db).create_supplier(payload))


@router.patch("/suppliers/{supplier_id}", response_model=SupplierResponse)
def update_supplier(
    supplier_id: int,
    payload: SupplierUpdate,
    _actor: User = Depends(require_permission("suppliers:write")),
    db: Session = Depends(get_db),
) -> SupplierResponse:
    """Update a supplier."""
    return SupplierResponse.model_validate(SupplierService(db).update_supplier(supplier_id, payload))


@router.delete("/suppliers/{supplier_id}", status_code=204)
def delete_supplier(
    supplier_id: int,
    _actor: User = Depends(require_permission("suppliers:write")),
    db: Session = Depends(get_db),
) -> None:
    """Soft-delete a supplier."""
    SupplierService(db).delete_supplier(supplier_id)


@router.get("/suppliers/{supplier_id}", response_model=SupplierResponse)
def get_supplier(
    supplier_id: int,
    _actor: User = Depends(require_permission("suppliers:read")),
    db: Session = Depends(get_db),
) -> SupplierResponse:
    """Fetch a single supplier by ID."""
    return SupplierResponse.model_validate(SupplierRepository(db).get_or_404(supplier_id))


@router.get("/customers", response_model=PaginatedResponse[CustomerResponse])
def list_customers(
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=200),
    query: str | None = None,
    customer_type: str | None = None,
    is_active: bool | None = None,
    _actor: User = Depends(require_permission("customers:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[CustomerResponse]:
    """List and search customers."""
    res = CustomerService(db).search_customers(
        PaginationParams(page=page, page_size=page_size),
        query=query,
        customer_type=customer_type,
        is_active=is_active,
    )
    return PaginatedResponse[CustomerResponse](
        items=[CustomerResponse.model_validate(c) for c in res.items],
        total=res.total,
        page=res.page,
        page_size=res.page_size,
        total_pages=res.total_pages,
    )


@router.post("/customers", response_model=CustomerResponse, status_code=201)
def create_customer(
    payload: CustomerCreate,
    _actor: User = Depends(require_permission("customers:write")),
    db: Session = Depends(get_db),
) -> CustomerResponse:
    """Create a new customer."""
    return CustomerResponse.model_validate(CustomerService(db).create_customer(payload))


@router.patch("/customers/{customer_id}", response_model=CustomerResponse)
def update_customer(
    customer_id: int,
    payload: CustomerUpdate,
    _actor: User = Depends(require_permission("customers:write")),
    db: Session = Depends(get_db),
) -> CustomerResponse:
    """Update a customer."""
    return CustomerResponse.model_validate(CustomerService(db).update_customer(customer_id, payload))


@router.delete("/customers/{customer_id}", status_code=204)
def delete_customer(
    customer_id: int,
    _actor: User = Depends(require_permission("customers:write")),
    db: Session = Depends(get_db),
) -> None:
    """Soft-delete a customer."""
    CustomerService(db).delete_customer(customer_id)


@router.get("/customers/{customer_id}", response_model=CustomerResponse)
def get_customer(
    customer_id: int,
    _actor: User = Depends(require_permission("customers:read")),
    db: Session = Depends(get_db),
) -> CustomerResponse:
    """Fetch a single customer by ID."""
    return CustomerResponse.model_validate(CustomerRepository(db).get_or_404(customer_id))
