"""Catalog repositories: Category, Brand, TaxRate, and DiscountRule."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from stockmaster.models.catalog import Brand, Category, DiscountRule, TaxRate
from stockmaster.repositories.base import BaseRepository


class CategoryRepository(BaseRepository[Category]):
    """Data access for product categories."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, Category)

    def get_by_code(self, code: str) -> Category | None:
        """Find a category by code."""
        stmt = self._base_query().where(Category.code == code.strip().upper())
        return self.db.execute(stmt).scalar_one_or_none()


class BrandRepository(BaseRepository[Brand]):
    """Data access for brands."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, Brand)

    def get_by_code(self, code: str) -> Brand | None:
        """Find a brand by code."""
        stmt = self._base_query().where(Brand.code == code.strip().upper())
        return self.db.execute(stmt).scalar_one_or_none()

    def get_by_name(self, name: str) -> Brand | None:
        """Find a brand by name."""
        stmt = self._base_query().where(Brand.name == name.strip())
        return self.db.execute(stmt).scalar_one_or_none()


class TaxRateRepository(BaseRepository[TaxRate]):
    """Data access for tax rates."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, TaxRate)

    def get_by_code(self, code: str) -> TaxRate | None:
        """Find a tax rate by code."""
        stmt = select(TaxRate).where(TaxRate.code == code.strip().upper())
        return self.db.execute(stmt).scalar_one_or_none()


class DiscountRuleRepository(BaseRepository[DiscountRule]):
    """Data access for discount rules."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, DiscountRule)

    def get_by_code(self, code: str) -> DiscountRule | None:
        """Find a discount rule by code."""
        stmt = select(DiscountRule).where(DiscountRule.code == code.strip().upper())
        return self.db.execute(stmt).scalar_one_or_none()
