"""Supplier and Customer management services."""

from __future__ import annotations

from sqlalchemy.orm import Session

from stockmaster.core.exceptions import ConflictError
from stockmaster.core.pagination import PaginatedResponse, PaginationParams
from stockmaster.core.validators import validate_code, validate_email
from stockmaster.models.partner import Customer, Supplier
from stockmaster.repositories.partner_repo import CustomerRepository, SupplierRepository
from stockmaster.schemas.partner import (
    CustomerCreate,
    CustomerUpdate,
    SupplierCreate,
    SupplierUpdate,
)


class SupplierService:
    """Supplier CRUD and search operations."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = SupplierRepository(db)

    def create_supplier(self, payload: SupplierCreate) -> Supplier:
        """Create a new supplier."""
        code = validate_code(payload.code, "Supplier Code")
        if self.repo.get_by_code(code) is not None:
            raise ConflictError(f"Supplier code '{code}' already exists.")
        data = payload.model_dump()
        data["code"] = code
        if data.get("email"):
            data["email"] = validate_email(data["email"])
        supplier = self.repo.create(Supplier(**data))
        self.db.commit()
        return supplier

    def update_supplier(self, supplier_id: int, payload: SupplierUpdate) -> Supplier:
        """Update supplier details."""
        supplier = self.repo.get_or_404(supplier_id)
        updates = payload.model_dump(exclude_unset=True)
        if updates.get("email"):
            updates["email"] = validate_email(updates["email"])
        updated = self.repo.update(supplier, updates)
        self.db.commit()
        return updated

    def delete_supplier(self, supplier_id: int) -> None:
        """Soft-delete a supplier."""
        supplier = self.repo.get_or_404(supplier_id)
        self.repo.soft_delete(supplier)
        self.db.commit()

    def search_suppliers(
        self,
        params: PaginationParams,
        *,
        query: str | None = None,
        is_active: bool | None = None,
    ) -> PaginatedResponse[Supplier]:
        """Search and paginate suppliers."""
        return self.repo.search(params, query=query, is_active=is_active)


class CustomerService:
    """Customer CRUD and search operations."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = CustomerRepository(db)

    def create_customer(self, payload: CustomerCreate) -> Customer:
        """Create a new customer."""
        code = validate_code(payload.code, "Customer Code")
        if self.repo.get_by_code(code) is not None:
            raise ConflictError(f"Customer code '{code}' already exists.")
        data = payload.model_dump()
        data["code"] = code
        if data.get("email"):
            data["email"] = validate_email(data["email"])
        customer = self.repo.create(Customer(**data))
        self.db.commit()
        return customer

    def update_customer(self, customer_id: int, payload: CustomerUpdate) -> Customer:
        """Update customer details."""
        customer = self.repo.get_or_404(customer_id)
        updates = payload.model_dump(exclude_unset=True)
        if updates.get("email"):
            updates["email"] = validate_email(updates["email"])
        updated = self.repo.update(customer, updates)
        self.db.commit()
        return updated

    def delete_customer(self, customer_id: int) -> None:
        """Soft-delete a customer."""
        customer = self.repo.get_or_404(customer_id)
        self.repo.soft_delete(customer)
        self.db.commit()

    def search_customers(
        self,
        params: PaginationParams,
        *,
        query: str | None = None,
        customer_type: str | None = None,
        is_active: bool | None = None,
    ) -> PaginatedResponse[Customer]:
        """Search and paginate customers."""
        return self.repo.search(
            params,
            query=query,
            customer_type=customer_type,
            is_active=is_active,
        )
