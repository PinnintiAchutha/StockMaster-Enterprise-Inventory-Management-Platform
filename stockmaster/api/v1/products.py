"""Product management endpoints: CRUD, SKU generation, barcodes, image upload, import/export."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, File, Query, Response, UploadFile
from sqlalchemy.orm import Session

from stockmaster.api.deps import require_permission
from stockmaster.core.pagination import PaginatedResponse, PaginationParams
from stockmaster.db.session import get_db
from stockmaster.models.user import User
from stockmaster.repositories.product_repo import ProductRepository
from stockmaster.schemas.product import (
    ProductBarcodeCreate,
    ProductBarcodeResponse,
    ProductCreate,
    ProductImportSummary,
    ProductResponse,
    ProductUpdate,
)
from stockmaster.services.product_service import ProductService

router = APIRouter(prefix="/products", tags=["Products"])


@router.get("", response_model=PaginatedResponse[ProductResponse])
def list_products(
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=200),
    query: str | None = None,
    category_id: int | None = None,
    brand_id: int | None = None,
    status: str | None = None,
    is_active: bool | None = None,
    sort_by: str = "id",
    sort_order: str = Query("desc", pattern="^(asc|desc)$"),
    _actor: User = Depends(require_permission("products:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[ProductResponse]:
    """Search, filter, sort, and paginate products."""
    params = PaginationParams(page=page, page_size=page_size, sort_by=sort_by, sort_order=sort_order)
    res = ProductService(db).search_products(
        params,
        query=query,
        category_id=category_id,
        brand_id=brand_id,
        status=status,
        is_active=is_active,
    )
    return PaginatedResponse[ProductResponse](
        items=[ProductResponse.model_validate(p) for p in res.items],
        total=res.total,
        page=res.page,
        page_size=res.page_size,
        total_pages=res.total_pages,
    )


@router.get("/generate-sku")
def generate_sku(
    prefix: str = Query("SKU", min_length=1, max_length=12),
    _actor: User = Depends(require_permission("products:write")),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    """Generate a unique SKU code."""
    return {"sku": ProductService(db).generate_unique_sku(prefix=prefix)}


@router.get("/export/csv")
def export_products_csv(
    _actor: User = Depends(require_permission("products:read")),
    db: Session = Depends(get_db),
) -> Response:
    """Export all active products to CSV."""
    df = ProductService(db).export_products_dataframe()
    return Response(
        content=df.to_csv(index=False),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=stockmaster_products.csv"},
    )


@router.post("/import", response_model=ProductImportSummary)
async def import_products(
    file: UploadFile = File(...),
    actor: User = Depends(require_permission("products:write")),
    db: Session = Depends(get_db),
) -> ProductImportSummary:
    """Import or update products from a CSV or Excel file."""
    content = await file.read()
    ext = Path(file.filename or "products.csv").suffix
    return ProductService(db).import_from_bytes(content, ext, actor=actor)


@router.get("/{product_id}", response_model=ProductResponse)
def get_product(
    product_id: int,
    _actor: User = Depends(require_permission("products:read")),
    db: Session = Depends(get_db),
) -> ProductResponse:
    """Fetch a single product by ID."""
    product = ProductRepository(db).get_or_404(product_id)
    return ProductResponse.model_validate(product)


@router.post("", response_model=ProductResponse, status_code=201)
def create_product(
    payload: ProductCreate,
    actor: User = Depends(require_permission("products:write")),
    db: Session = Depends(get_db),
) -> ProductResponse:
    """Create a new product."""
    product = ProductService(db).create_product(payload, actor=actor)
    return ProductResponse.model_validate(product)


@router.patch("/{product_id}", response_model=ProductResponse)
def update_product(
    product_id: int,
    payload: ProductUpdate,
    actor: User = Depends(require_permission("products:write")),
    db: Session = Depends(get_db),
) -> ProductResponse:
    """Update an existing product."""
    product = ProductService(db).update_product(product_id, payload, actor=actor)
    return ProductResponse.model_validate(product)


@router.delete("/{product_id}", status_code=204)
def delete_product(
    product_id: int,
    actor: User = Depends(require_permission("products:delete")),
    db: Session = Depends(get_db),
) -> None:
    """Soft-delete a product if no stock remains on hand."""
    ProductService(db).delete_product(product_id, actor=actor)


@router.post("/{product_id}/barcodes", response_model=ProductBarcodeResponse, status_code=201)
def add_product_barcode(
    product_id: int,
    payload: ProductBarcodeCreate,
    _actor: User = Depends(require_permission("products:write")),
    db: Session = Depends(get_db),
) -> ProductBarcodeResponse:
    """Attach an additional barcode to a product."""
    bc = ProductService(db).add_barcode(product_id, payload)
    return ProductBarcodeResponse.model_validate(bc)


@router.post("/{product_id}/image", response_model=ProductResponse)
async def upload_product_image(
    product_id: int,
    file: UploadFile = File(...),
    _actor: User = Depends(require_permission("products:write")),
    db: Session = Depends(get_db),
) -> ProductResponse:
    """Upload a local product image."""
    content = await file.read()
    product = ProductService(db).save_product_image(product_id, file.filename or "image.png", content)
    return ProductResponse.model_validate(product)
