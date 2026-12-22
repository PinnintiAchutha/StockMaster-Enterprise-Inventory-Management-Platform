"""Extended Commerce API: Product Variants, Barcode Scanner, Vendor Contracts, Customer Ledger & Price Lists."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from stockmaster.api.deps import require_permission
from stockmaster.db.session import get_db
from stockmaster.models.commerce_ext import PriceList, VendorContract
from stockmaster.models.user import User
from stockmaster.schemas.commerce_ext import (
    PriceListCreate,
    PriceListItemCreate,
    PriceListItemResponse,
    PriceListResponse,
    ProductVariantCreate,
    ProductVariantResponse,
    ScanEventCreate,
    ScanEventResponse,
    ScanSessionCreate,
    ScanSessionResponse,
    VendorContractCreate,
    VendorContractResponse,
)
from stockmaster.services.barcode_scanner_service import BarcodeScannerService
from stockmaster.services.commerce_ext_service import (
    CustomerLedgerService,
    PriceListService,
    VendorContractService,
)
from stockmaster.services.variant_service import VariantService

router = APIRouter(tags=["Variants, Scanner, Contracts & Price Lists"])


@router.post("/variants", response_model=ProductVariantResponse, status_code=201)
def create_variant(
    payload: ProductVariantCreate,
    _actor: User = Depends(require_permission("products:write")),
    db: Session = Depends(get_db),
) -> ProductVariantResponse:
    """Create a product SKU variant."""
    return ProductVariantResponse.model_validate(VariantService(db).create_variant(payload))


@router.get("/products/{product_id}/variants", response_model=list[ProductVariantResponse])
def list_product_variants(
    product_id: int,
    _actor: User = Depends(require_permission("products:read")),
    db: Session = Depends(get_db),
) -> list[ProductVariantResponse]:
    """List all variants of a product."""
    return [ProductVariantResponse.model_validate(v) for v in VariantService(db).list_by_product(product_id)]


@router.get("/variants/{variant_id}/pricing")
def get_variant_pricing(
    variant_id: int,
    _actor: User = Depends(require_permission("products:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Get effective pricing and stock for a variant."""
    return VariantService(db).get_effective_pricing(variant_id)


@router.post("/scanner/sessions", response_model=ScanSessionResponse, status_code=201)
def start_scan_session(
    payload: ScanSessionCreate,
    actor: User = Depends(require_permission("inventory:read")),
    db: Session = Depends(get_db),
) -> ScanSessionResponse:
    """Start a warehouse barcode scanning session."""
    return ScanSessionResponse.model_validate(BarcodeScannerService(db).start_session(payload, actor=actor))


@router.post("/scanner/sessions/{session_id}/scan", response_model=ScanEventResponse, status_code=201)
def record_barcode_scan(
    session_id: int,
    payload: ScanEventCreate,
    _actor: User = Depends(require_permission("inventory:read")),
    db: Session = Depends(get_db),
) -> ScanEventResponse:
    """Record a barcode scan event in an open session."""
    return ScanEventResponse.model_validate(BarcodeScannerService(db).record_scan(session_id, payload))


@router.post("/scanner/sessions/{session_id}/close")
def close_scan_session(
    session_id: int,
    _actor: User = Depends(require_permission("inventory:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Close a scan session and return matched SKU summary."""
    return BarcodeScannerService(db).close_session(session_id)


@router.get("/contracts", response_model=list[VendorContractResponse])
def list_vendor_contracts(
    _actor: User = Depends(require_permission("suppliers:read")),
    db: Session = Depends(get_db),
) -> list[VendorContractResponse]:
    """List all supplier vendor contracts."""
    return [
        VendorContractResponse.model_validate(c)
        for c in db.execute(select(VendorContract)).scalars().all()
    ]


@router.post("/contracts", response_model=VendorContractResponse, status_code=201)
def create_vendor_contract(
    payload: VendorContractCreate,
    actor: User = Depends(require_permission("suppliers:write")),
    db: Session = Depends(get_db),
) -> VendorContractResponse:
    """Create a new supplier contract."""
    return VendorContractResponse.model_validate(
        VendorContractService(db).create_contract(payload, actor=actor)
    )


@router.get("/contracts/{contract_id}/attainment")
def get_contract_attainment(
    contract_id: int,
    _actor: User = Depends(require_permission("suppliers:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Evaluate supplier contract spend attainment."""
    return VendorContractService(db).evaluate_commitment(contract_id)


@router.get("/customers/{customer_id}/ledger")
def get_customer_ledger(
    customer_id: int,
    _actor: User = Depends(require_permission("customers:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Get chronological customer transaction ledger and loyalty points."""
    return CustomerLedgerService(db).get_customer_ledger(customer_id)


@router.post("/customers/{customer_id}/loyalty")
def award_customer_loyalty(
    customer_id: int,
    purchase_amount: Decimal = Query(..., gt=Decimal("0")),
    _actor: User = Depends(require_permission("customers:write")),
    db: Session = Depends(get_db),
) -> dict[str, int]:
    """Award loyalty points for a customer purchase amount."""
    total = CustomerLedgerService(db).award_loyalty_points(customer_id, purchase_amount)
    return {"loyalty_points": total}


@router.get("/price-lists", response_model=list[PriceListResponse])
def list_price_lists(
    _actor: User = Depends(require_permission("products:read")),
    db: Session = Depends(get_db),
) -> list[PriceListResponse]:
    """List all customer-segment price lists."""
    return [PriceListResponse.model_validate(p) for p in db.execute(select(PriceList)).scalars().all()]


@router.post("/price-lists", response_model=PriceListResponse, status_code=201)
def create_price_list(
    payload: PriceListCreate,
    _actor: User = Depends(require_permission("settings:write")),
    db: Session = Depends(get_db),
) -> PriceListResponse:
    """Create a B2B/wholesale price list."""
    return PriceListResponse.model_validate(PriceListService(db).create_price_list(payload))


@router.post("/price-lists/{price_list_id}/items", response_model=PriceListItemResponse, status_code=201)
def set_price_list_item(
    price_list_id: int,
    payload: PriceListItemCreate,
    _actor: User = Depends(require_permission("settings:write")),
    db: Session = Depends(get_db),
) -> PriceListItemResponse:
    """Set a product price override in a price list."""
    return PriceListItemResponse.model_validate(PriceListService(db).set_item_price(price_list_id, payload))


@router.get("/price-lists/{price_list_id}/resolve")
def resolve_price_list_item(
    price_list_id: int,
    product_id: int = Query(...),
    quantity: int = Query(1, ge=1),
    _actor: User = Depends(require_permission("products:read")),
    db: Session = Depends(get_db),
) -> dict[str, float]:
    """Resolve unit price for a product & quantity using a price list."""
    price = PriceListService(db).resolve_price(price_list_id, product_id, quantity)
    return {"unit_price": float(price)}
