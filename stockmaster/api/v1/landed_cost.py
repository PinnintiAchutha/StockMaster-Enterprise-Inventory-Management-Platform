"""Landed Cost Allocation and Offline FX Rate API endpoints."""

from __future__ import annotations

from decimal import Decimal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from stockmaster.api.deps import require_permission
from stockmaster.db.session import get_db
from stockmaster.models.landed_cost import CurrencyRate, LandedCostVoucher
from stockmaster.models.user import User
from stockmaster.schemas.landed_cost import (
    CurrencyConvertResult,
    CurrencyRateCreate,
    CurrencyRateResponse,
    LandedCostVoucherCreate,
    LandedCostVoucherResponse,
)
from stockmaster.services.landed_cost_p4_service import (
    LandedCostVoucherService,
    OfflineCurrencyService,
)

router = APIRouter(prefix="/landed-cost", tags=["Landed Cost & Offline FX"])


@router.get("/fx-rates", response_model=list[CurrencyRateResponse])
def list_fx_rates(
    _actor: User = Depends(require_permission("purchases:read")),
    db: Session = Depends(get_db),
) -> list[CurrencyRateResponse]:
    """List stored offline exchange rates."""
    stmt = select(CurrencyRate).order_by(CurrencyRate.effective_date.desc())
    return [CurrencyRateResponse.model_validate(r) for r in db.scalars(stmt).all()]


@router.post("/fx-rates", response_model=CurrencyRateResponse, status_code=201)
def upsert_fx_rate(
    payload: CurrencyRateCreate,
    _actor: User = Depends(require_permission("purchases:write")),
    db: Session = Depends(get_db),
) -> CurrencyRateResponse:
    """Create or update an offline exchange rate."""
    rate = OfflineCurrencyService(db).upsert_rate(payload)
    db.commit()
    return CurrencyRateResponse.model_validate(rate)


@router.get("/fx-convert", response_model=CurrencyConvertResult)
def convert_currency(
    amount: Decimal = Query(gt=0),
    from_currency: str = Query(min_length=3, max_length=8),
    to_currency: str = Query(min_length=3, max_length=8),
    _actor: User = Depends(require_permission("purchases:read")),
    db: Session = Depends(get_db),
) -> CurrencyConvertResult:
    """Convert an amount using offline exchange rates."""
    return OfflineCurrencyService(db).convert(amount, from_currency, to_currency)


@router.get("/vouchers", response_model=list[LandedCostVoucherResponse])
def list_landed_cost_vouchers(
    _actor: User = Depends(require_permission("purchases:read")),
    db: Session = Depends(get_db),
) -> list[LandedCostVoucherResponse]:
    """List landed cost vouchers."""
    stmt = select(LandedCostVoucher).order_by(LandedCostVoucher.id.desc())
    return [LandedCostVoucherResponse.model_validate(v) for v in db.scalars(stmt).all()]


@router.post("/vouchers", response_model=LandedCostVoucherResponse, status_code=201)
def create_landed_cost_voucher(
    payload: LandedCostVoucherCreate,
    _actor: User = Depends(require_permission("purchases:write")),
    db: Session = Depends(get_db),
) -> LandedCostVoucherResponse:
    """Create a draft landed cost voucher for a purchase order."""
    voucher = LandedCostVoucherService(db).create_voucher(payload)
    db.commit()
    return LandedCostVoucherResponse.model_validate(voucher)


@router.post("/vouchers/{voucher_id}/allocate", response_model=LandedCostVoucherResponse)
def allocate_landed_cost_voucher(
    voucher_id: int,
    _actor: User = Depends(require_permission("purchases:write")),
    db: Session = Depends(get_db),
) -> LandedCostVoucherResponse:
    """Allocate landed cost overhead across PO items."""
    voucher = LandedCostVoucherService(db).allocate_voucher(voucher_id)
    db.commit()
    return LandedCostVoucherResponse.model_validate(voucher)
