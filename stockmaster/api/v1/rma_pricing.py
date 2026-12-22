"""Sales Fulfillment (Pick-Pack-Ship), RMA Returns/Refunds, and Pricing/Tax Engine API."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from stockmaster.api.deps import require_permission
from stockmaster.db.session import get_db
from stockmaster.models.rma_fulfillment import FulfillmentWave, RMARequest, TieredDiscountRule
from stockmaster.models.user import User
from stockmaster.schemas.rma_fulfillment import (
    FulfillmentWaveCreate,
    FulfillmentWaveResponse,
    PriceQuoteRequest,
    RMACreate,
    RMAInspectRequest,
    RMAResponse,
    TieredDiscountCreate,
    TieredDiscountResponse,
)
from stockmaster.services.pick_pack_ship_service import PickPackShipService
from stockmaster.services.pricing_tax_engine import PricingTaxEngine
from stockmaster.services.rma_service import RMAService

router = APIRouter(prefix="/commerce", tags=["Fulfillment, RMA & Pricing"])


@router.get("/waves", response_model=list[FulfillmentWaveResponse])
def list_waves(
    _actor: User = Depends(require_permission("sales:read")),
    db: Session = Depends(get_db),
) -> list[FulfillmentWaveResponse]:
    """List Pick-Pack-Ship fulfillment waves."""
    return [
        FulfillmentWaveResponse.model_validate(w)
        for w in db.execute(select(FulfillmentWave).order_by(FulfillmentWave.id.desc())).scalars().all()
    ]


@router.post("/waves", response_model=FulfillmentWaveResponse, status_code=201)
def start_wave(
    payload: FulfillmentWaveCreate,
    actor: User = Depends(require_permission("sales:dispatch")),
    db: Session = Depends(get_db),
) -> FulfillmentWaveResponse:
    """Start a Pick-Pack-Ship wave for a sales order."""
    return FulfillmentWaveResponse.model_validate(PickPackShipService(db).start_wave(payload, actor=actor))


@router.post("/waves/{wave_id}/pick", response_model=FulfillmentWaveResponse)
def mark_wave_picked(
    wave_id: int,
    actor: User = Depends(require_permission("sales:dispatch")),
    db: Session = Depends(get_db),
) -> FulfillmentWaveResponse:
    """Mark a fulfillment wave as picked."""
    return FulfillmentWaveResponse.model_validate(PickPackShipService(db).mark_picked(wave_id, actor=actor))


@router.post("/waves/{wave_id}/pack", response_model=FulfillmentWaveResponse)
def mark_wave_packed(
    wave_id: int,
    actor: User = Depends(require_permission("sales:dispatch")),
    db: Session = Depends(get_db),
) -> FulfillmentWaveResponse:
    """Mark a fulfillment wave as packed."""
    return FulfillmentWaveResponse.model_validate(PickPackShipService(db).mark_packed(wave_id, actor=actor))


@router.post("/waves/{wave_id}/ship", response_model=FulfillmentWaveResponse)
def mark_wave_shipped(
    wave_id: int,
    carrier: str,
    tracking_number: str,
    _actor: User = Depends(require_permission("sales:dispatch")),
    db: Session = Depends(get_db),
) -> FulfillmentWaveResponse:
    """Mark a fulfillment wave as shipped."""
    return FulfillmentWaveResponse.model_validate(
        PickPackShipService(db).mark_shipped(wave_id, carrier=carrier, tracking_number=tracking_number)
    )


@router.get("/rma", response_model=list[RMAResponse])
def list_rmas(
    _actor: User = Depends(require_permission("returns:read")),
    db: Session = Depends(get_db),
) -> list[RMAResponse]:
    """List RMA requests."""
    return [
        RMAResponse.model_validate(r)
        for r in db.execute(select(RMARequest).order_by(RMARequest.id.desc())).scalars().all()
    ]


@router.post("/rma", response_model=RMAResponse, status_code=201)
def create_rma(
    payload: RMACreate,
    actor: User = Depends(require_permission("returns:write")),
    db: Session = Depends(get_db),
) -> RMAResponse:
    """Submit a customer RMA request."""
    return RMAResponse.model_validate(RMAService(db).create_rma(payload, actor=actor))


@router.post("/rma/{rma_id}/approve", response_model=RMAResponse)
def approve_rma(
    rma_id: int,
    _actor: User = Depends(require_permission("returns:write")),
    db: Session = Depends(get_db),
) -> RMAResponse:
    """Approve an RMA request."""
    return RMAResponse.model_validate(RMAService(db).approve_rma(rma_id))


@router.post("/rma/{rma_id}/inspect-refund", response_model=RMAResponse)
def inspect_and_refund_rma(
    rma_id: int,
    payload: RMAInspectRequest,
    actor: User = Depends(require_permission("returns:write")),
    db: Session = Depends(get_db),
) -> RMAResponse:
    """Inspect returned goods and issue credit memo refund."""
    return RMAResponse.model_validate(
        RMAService(db).inspect_and_refund(rma_id, payload, actor=actor)
    )


@router.get("/tiered-discounts", response_model=list[TieredDiscountResponse])
def list_tiered_discounts(
    _actor: User = Depends(require_permission("sales:read")),
    db: Session = Depends(get_db),
) -> list[TieredDiscountResponse]:
    """List tiered volume discount rules."""
    return [
        TieredDiscountResponse.model_validate(t)
        for t in db.execute(select(TieredDiscountRule)).scalars().all()
    ]


@router.post("/tiered-discounts", response_model=TieredDiscountResponse, status_code=201)
def create_tiered_discount(
    payload: TieredDiscountCreate,
    _actor: User = Depends(require_permission("settings:write")),
    db: Session = Depends(get_db),
) -> TieredDiscountResponse:
    """Create a volume-based tiered discount rule."""
    return TieredDiscountResponse.model_validate(PricingTaxEngine(db).create_tiered_discount(payload))


@router.post("/quote")
def quote_price(
    payload: PriceQuoteRequest,
    _actor: User = Depends(require_permission("sales:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Compute itemized price quote with tiered discounts, promo codes, and taxes."""
    return PricingTaxEngine(db).quote_price(payload)
