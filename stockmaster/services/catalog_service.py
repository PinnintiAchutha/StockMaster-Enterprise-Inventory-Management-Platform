"""Catalog services: Category, Brand, TaxRate, and DiscountRule."""

from __future__ import annotations

from sqlalchemy.orm import Session

from stockmaster.core.exceptions import BusinessRuleError, ConflictError
from stockmaster.core.validators import validate_code
from stockmaster.models.catalog import Brand, Category, DiscountRule, TaxRate
from stockmaster.repositories.catalog_repo import (
    BrandRepository,
    CategoryRepository,
    DiscountRuleRepository,
    TaxRateRepository,
)
from stockmaster.schemas.catalog import (
    BrandCreate,
    BrandUpdate,
    CategoryCreate,
    CategoryUpdate,
    DiscountRuleCreate,
    TaxRateCreate,
)


class CategoryService:
    """Category management including hierarchy validation."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = CategoryRepository(db)

    def create_category(self, payload: CategoryCreate) -> Category:
        """Create a new product category."""
        code = validate_code(payload.code, "Category Code")
        if self.repo.get_by_code(code) is not None:
            raise ConflictError(f"Category code '{code}' already exists.")
        if payload.parent_id is not None:
            self.repo.get_or_404(payload.parent_id)
        data = payload.model_dump()
        data["code"] = code
        cat = self.repo.create(Category(**data))
        self.db.commit()
        return cat

    def update_category(self, category_id: int, payload: CategoryUpdate) -> Category:
        """Update category details while preventing circular parent references."""
        cat = self.repo.get_or_404(category_id)
        updates = payload.model_dump(exclude_unset=True)
        if "parent_id" in updates and updates["parent_id"] is not None:
            if updates["parent_id"] == category_id:
                raise BusinessRuleError("Category cannot be its own parent.")
            self.repo.get_or_404(updates["parent_id"])
        updated = self.repo.update(cat, updates)
        self.db.commit()
        return updated

    def delete_category(self, category_id: int) -> None:
        """Soft-delete a category."""
        cat = self.repo.get_or_404(category_id)
        self.repo.soft_delete(cat)
        self.db.commit()


class BrandService:
    """Brand management operations."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = BrandRepository(db)

    def create_brand(self, payload: BrandCreate) -> Brand:
        """Create a new brand."""
        code = validate_code(payload.code, "Brand Code")
        if self.repo.get_by_code(code) is not None:
            raise ConflictError(f"Brand code '{code}' already exists.")
        if self.repo.get_by_name(payload.name) is not None:
            raise ConflictError(f"Brand '{payload.name}' already exists.")
        data = payload.model_dump()
        data["code"] = code
        brand = self.repo.create(Brand(**data))
        self.db.commit()
        return brand

    def update_brand(self, brand_id: int, payload: BrandUpdate) -> Brand:
        """Update brand details."""
        brand = self.repo.get_or_404(brand_id)
        updates = payload.model_dump(exclude_unset=True)
        updated = self.repo.update(brand, updates)
        self.db.commit()
        return updated

    def delete_brand(self, brand_id: int) -> None:
        """Soft-delete a brand."""
        brand = self.repo.get_or_404(brand_id)
        self.repo.soft_delete(brand)
        self.db.commit()


class TaxRateService:
    """Tax rate configuration service."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = TaxRateRepository(db)

    def create_tax_rate(self, payload: TaxRateCreate) -> TaxRate:
        """Create a new tax rate."""
        code = validate_code(payload.code, "Tax Code")
        if self.repo.get_by_code(code) is not None:
            raise ConflictError(f"Tax code '{code}' already exists.")
        data = payload.model_dump()
        data["code"] = code
        tax = self.repo.create(TaxRate(**data))
        self.db.commit()
        return tax


class DiscountRuleService:
    """Discount rule management and calculation service."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = DiscountRuleRepository(db)

    def create_rule(self, payload: DiscountRuleCreate) -> DiscountRule:
        """Create a new discount rule."""
        code = validate_code(payload.code, "Discount Code")
        if self.repo.get_by_code(code) is not None:
            raise ConflictError(f"Discount code '{code}' already exists.")
        data = payload.model_dump()
        data["code"] = code
        rule = self.repo.create(DiscountRule(**data))
        self.db.commit()
        return rule
