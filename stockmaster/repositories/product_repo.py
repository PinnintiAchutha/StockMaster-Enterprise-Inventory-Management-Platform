"""Product repository with search, SKU/barcode lookup, and filtering."""

from __future__ import annotations

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from stockmaster.core.pagination import PaginatedResponse, PaginationParams
from stockmaster.models.product import Product, ProductBarcode
from stockmaster.repositories.base import BaseRepository


class ProductRepository(BaseRepository[Product]):
    """Data access for products and their barcodes."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, Product)

    def get_by_sku(self, sku: str) -> Product | None:
        """Find a non-deleted product by SKU."""
        stmt = self._base_query().where(Product.sku == sku.strip().upper())
        return self.db.execute(stmt).scalar_one_or_none()

    def get_by_barcode(self, barcode: str) -> Product | None:
        """Find a product by primary or secondary barcode."""
        cleaned = barcode.strip()
        stmt = self._base_query().where(Product.barcode == cleaned)
        product = self.db.execute(stmt).scalar_one_or_none()
        if product is not None:
            return product

        alt_stmt = (
            select(Product)
            .join(ProductBarcode, ProductBarcode.product_id == Product.id)
            .where(ProductBarcode.barcode == cleaned, Product.is_deleted.is_(False))
        )
        return self.db.execute(alt_stmt).scalar_one_or_none()

    def search(
        self,
        params: PaginationParams,
        *,
        query: str | None = None,
        category_id: int | None = None,
        brand_id: int | None = None,
        status: str | None = None,
        is_active: bool | None = None,
    ) -> PaginatedResponse[Product]:
        """Search and paginate products with multi-attribute filters."""
        filters = []
        if query:
            pattern = f"%{query.strip()}%"
            filters.append(
                or_(
                    Product.sku.ilike(pattern),
                    Product.name.ilike(pattern),
                    Product.barcode.ilike(pattern),
                    Product.description.ilike(pattern),
                )
            )
        if category_id is not None:
            filters.append(Product.category_id == category_id)
        if brand_id is not None:
            filters.append(Product.brand_id == brand_id)
        if status is not None:
            filters.append(Product.status == status)
        if is_active is not None:
            filters.append(Product.is_active.is_(is_active))
        return self.paginate(params, filters=filters)
