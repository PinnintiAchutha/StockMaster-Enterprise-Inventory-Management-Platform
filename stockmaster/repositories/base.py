"""Generic base repository providing common CRUD, filtering, and pagination."""

from __future__ import annotations

from typing import Any, TypeVar

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from stockmaster.core.exceptions import NotFoundError
from stockmaster.core.pagination import PaginatedResponse, PaginationParams
from stockmaster.db.base import Base

ModelT = TypeVar("ModelT", bound=Base)


class BaseRepository[ModelT: Base]:
    """Base SQLAlchemy repository with pagination and soft-delete awareness."""

    def __init__(self, db: Session, model: type[ModelT]) -> None:
        self.db = db
        self.model = model

    def _base_query(self, include_deleted: bool = False):
        stmt = select(self.model)
        if not include_deleted and hasattr(self.model, "is_deleted"):
            stmt = stmt.where(self.model.is_deleted.is_(False))
        return stmt

    def get(self, entity_id: int, *, include_deleted: bool = False) -> ModelT | None:
        """Fetch a single record by primary key."""
        stmt = self._base_query(include_deleted=include_deleted).where(self.model.id == entity_id)
        return self.db.execute(stmt).scalar_one_or_none()

    def get_or_404(self, entity_id: int, *, include_deleted: bool = False) -> ModelT:
        """Fetch a record by ID or raise NotFoundError."""
        obj = self.get(entity_id, include_deleted=include_deleted)
        if obj is None:
            raise NotFoundError(f"{self.model.__name__} with id={entity_id} not found.")
        return obj

    def list_all(self, *, include_deleted: bool = False) -> list[ModelT]:
        """Return all non-deleted records."""
        stmt = self._base_query(include_deleted=include_deleted)
        return list(self.db.execute(stmt).scalars().all())

    def paginate(
        self,
        params: PaginationParams,
        *,
        filters: list[Any] | None = None,
        include_deleted: bool = False,
    ) -> PaginatedResponse[ModelT]:
        """Execute a paginated, sorted query with optional SQLAlchemy filter expressions."""
        stmt = self._base_query(include_deleted=include_deleted)
        count_stmt = select(func.count()).select_from(self.model)
        if not include_deleted and hasattr(self.model, "is_deleted"):
            count_stmt = count_stmt.where(self.model.is_deleted.is_(False))

        if filters:
            for condition in filters:
                stmt = stmt.where(condition)
                count_stmt = count_stmt.where(condition)

        total = int(self.db.execute(count_stmt).scalar_one())

        sort_col = getattr(self.model, params.sort_by, self.model.id)
        order_expr = sort_col.asc() if params.sort_order == "asc" else sort_col.desc()
        stmt = stmt.order_by(order_expr).offset(params.offset).limit(params.page_size)
        items = list(self.db.execute(stmt).scalars().all())

        return PaginatedResponse.create(
            items=items,
            total=total,
            page=params.page,
            page_size=params.page_size,
        )

    def create(self, obj: ModelT) -> ModelT:
        """Persist a new ORM instance and flush to assign its ID."""
        self.db.add(obj)
        self.db.flush()
        self.db.refresh(obj)
        return obj

    def update(self, obj: ModelT, data: dict[str, Any]) -> ModelT:
        """Update attributes on an existing ORM instance."""
        for key, value in data.items():
            if hasattr(obj, key):
                setattr(obj, key, value)
        self.db.flush()
        self.db.refresh(obj)
        return obj

    def soft_delete(self, obj: ModelT) -> None:
        """Soft-delete if supported, otherwise hard-delete."""
        if hasattr(obj, "soft_delete"):
            obj.soft_delete()
            self.db.flush()
        else:
            self.db.delete(obj)
            self.db.flush()

    def count(self, *, filters: list[Any] | None = None) -> int:
        """Count matching records."""
        stmt = select(func.count()).select_from(self.model)
        if hasattr(self.model, "is_deleted"):
            stmt = stmt.where(self.model.is_deleted.is_(False))
        if filters:
            for condition in filters:
                stmt = stmt.where(condition)
        return int(self.db.execute(stmt).scalar_one())
