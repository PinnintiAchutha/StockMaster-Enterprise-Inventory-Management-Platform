"""Catalog endpoints: Categories, Brands, TaxRates, and DiscountRules."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from stockmaster.api.deps import require_permission
from stockmaster.db.session import get_db
from stockmaster.models.user import User
from stockmaster.repositories.catalog_repo import (
    BrandRepository,
    CategoryRepository,
    DiscountRuleRepository,
    TaxRateRepository,
)
from stockmaster.schemas.catalog import (
    BrandCreate,
    BrandResponse,
    BrandUpdate,
    CategoryCreate,
    CategoryResponse,
    CategoryUpdate,
    DiscountRuleCreate,
    DiscountRuleResponse,
    TaxRateCreate,
    TaxRateResponse,
)
from stockmaster.services.catalog_service import (
    BrandService,
    CategoryService,
    DiscountRuleService,
    TaxRateService,
)

router = APIRouter(tags=["Catalog"])


@router.get("/categories", response_model=list[CategoryResponse])
def list_categories(
    _actor: User = Depends(require_permission("categories:read")),
    db: Session = Depends(get_db),
) -> list[CategoryResponse]:
    """List all active categories."""
    return [CategoryResponse.model_validate(c) for c in CategoryRepository(db).list_all()]


@router.post("/categories", response_model=CategoryResponse, status_code=201)
def create_category(
    payload: CategoryCreate,
    _actor: User = Depends(require_permission("categories:write")),
    db: Session = Depends(get_db),
) -> CategoryResponse:
    """Create a new category."""
    return CategoryResponse.model_validate(CategoryService(db).create_category(payload))


@router.patch("/categories/{category_id}", response_model=CategoryResponse)
def update_category(
    category_id: int,
    payload: CategoryUpdate,
    _actor: User = Depends(require_permission("categories:write")),
    db: Session = Depends(get_db),
) -> CategoryResponse:
    """Update a category."""
    return CategoryResponse.model_validate(CategoryService(db).update_category(category_id, payload))


@router.delete("/categories/{category_id}", status_code=204)
def delete_category(
    category_id: int,
    _actor: User = Depends(require_permission("categories:write")),
    db: Session = Depends(get_db),
) -> None:
    """Soft-delete a category."""
    CategoryService(db).delete_category(category_id)


@router.get("/brands", response_model=list[BrandResponse])
def list_brands(
    _actor: User = Depends(require_permission("brands:read")),
    db: Session = Depends(get_db),
) -> list[BrandResponse]:
    """List all active brands."""
    return [BrandResponse.model_validate(b) for b in BrandRepository(db).list_all()]


@router.post("/brands", response_model=BrandResponse, status_code=201)
def create_brand(
    payload: BrandCreate,
    _actor: User = Depends(require_permission("brands:write")),
    db: Session = Depends(get_db),
) -> BrandResponse:
    """Create a new brand."""
    return BrandResponse.model_validate(BrandService(db).create_brand(payload))


@router.patch("/brands/{brand_id}", response_model=BrandResponse)
def update_brand(
    brand_id: int,
    payload: BrandUpdate,
    _actor: User = Depends(require_permission("brands:write")),
    db: Session = Depends(get_db),
) -> BrandResponse:
    """Update a brand."""
    return BrandResponse.model_validate(BrandService(db).update_brand(brand_id, payload))


@router.delete("/brands/{brand_id}", status_code=204)
def delete_brand(
    brand_id: int,
    _actor: User = Depends(require_permission("brands:write")),
    db: Session = Depends(get_db),
) -> None:
    """Soft-delete a brand."""
    BrandService(db).delete_brand(brand_id)


@router.get("/tax-rates", response_model=list[TaxRateResponse])
def list_tax_rates(
    _actor: User = Depends(require_permission("products:read")),
    db: Session = Depends(get_db),
) -> list[TaxRateResponse]:
    """List all configured tax rates."""
    return [TaxRateResponse.model_validate(t) for t in TaxRateRepository(db).list_all()]


@router.post("/tax-rates", response_model=TaxRateResponse, status_code=201)
def create_tax_rate(
    payload: TaxRateCreate,
    _actor: User = Depends(require_permission("settings:write")),
    db: Session = Depends(get_db),
) -> TaxRateResponse:
    """Create a new tax rate."""
    return TaxRateResponse.model_validate(TaxRateService(db).create_tax_rate(payload))


@router.get("/discount-rules", response_model=list[DiscountRuleResponse])
def list_discount_rules(
    _actor: User = Depends(require_permission("sales:read")),
    db: Session = Depends(get_db),
) -> list[DiscountRuleResponse]:
    """List all configured discount rules."""
    return [DiscountRuleResponse.model_validate(d) for d in DiscountRuleRepository(db).list_all()]


@router.post("/discount-rules", response_model=DiscountRuleResponse, status_code=201)
def create_discount_rule(
    payload: DiscountRuleCreate,
    _actor: User = Depends(require_permission("settings:write")),
    db: Session = Depends(get_db),
) -> DiscountRuleResponse:
    """Create a new discount rule."""
    return DiscountRuleResponse.model_validate(DiscountRuleService(db).create_rule(payload))
