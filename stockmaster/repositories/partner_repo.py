"""Partner repositories for Supplier and Customer."""

from __future__ import annotations

from sqlalchemy import or_
from sqlalchemy.orm import Session

from stockmaster.core.pagination import PaginatedResponse, PaginationParams
from stockmaster.models.partner import Customer, Supplier
from stockmaster.repositories.base import BaseRepository


class SupplierRepository(BaseRepository[Supplier]):
    """Data access for suppliers."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, Supplier)

    def get_by_code(self, code: str) -> Supplier | None:
        """Find a supplier by unique code."""
        stmt = self._base_query().where(Supplier.code == code.strip().upper())
        return self.db.execute(stmt).scalar_one_or_none()

    def search(
        self,
        params: PaginationParams,
        *,
        query: str | None = None,
        is_active: bool | None = None,
    ) -> PaginatedResponse[Supplier]:
        """Search and paginate suppliers."""
        filters = []
        if query:
            pattern = f"%{query.strip()}%"
            filters.append(
                or_(
                    Supplier.code.ilike(pattern),
                    Supplier.name.ilike(pattern),
                    Supplier.contact_person.ilike(pattern),
                    Supplier.email.ilike(pattern),
                )
            )
        if is_active is not None:
            filters.append(Supplier.is_active.is_(is_active))
        return self.paginate(params, filters=filters)


class CustomerRepository(BaseRepository[Customer]):
    """Data access for customers."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, Customer)

    def get_by_code(self, code: str) -> Customer | None:
        """Find a customer by unique code."""
        stmt = self._base_query().where(Customer.code == code.strip().upper())
        return self.db.execute(stmt).scalar_one_or_none()

    def search(
        self,
        params: PaginationParams,
        *,
        query: str | None = None,
        customer_type: str | None = None,
        is_active: bool | None = None,
    ) -> PaginatedResponse[Customer]:
        """Search and paginate customers."""
        filters = []
        if query:
            pattern = f"%{query.strip()}%"
            filters.append(
                or_(
                    Customer.code.ilike(pattern),
                    Customer.name.ilike(pattern),
                    Customer.contact_person.ilike(pattern),
                    Customer.email.ilike(pattern),
                )
            )
        if customer_type is not None:
            filters.append(Customer.customer_type == customer_type)
        if is_active is not None:
            filters.append(Customer.is_active.is_(is_active))
        return self.paginate(params, filters=filters)
