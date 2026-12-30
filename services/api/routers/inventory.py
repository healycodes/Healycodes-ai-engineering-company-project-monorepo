"""Inventory endpoints (FastAPI + SQLModel on Supabase).

There is no route to edit stock. It only changes through inbound and outbound orders.
Users come from TinyDB (get_current_user), everything else from Supabase (get_db).
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlmodel import Session

from auth.dependencies import get_current_user
from database import get_db
from inventory import service
from schemas import (
    AssetCreate,
    AssetEntryCreate,
    AssetEntryResponse,
    AssetExitCreate,
    AssetExitResponse,
    AssetResponse,
    InboundOrder,
    Office,
    OutboundOrder,
)
from users.models import User

router = APIRouter(prefix="/inventory", tags=["inventory"])


@router.get("/products", response_model=list[AssetResponse], summary="List assets with their current stock")
def list_products(
    office: Office | None = Query(None, description="Valencia or Miami"),
    db: Session = Depends(get_db),
) -> list[AssetResponse]:
    return service.list_assets(db, office)


@router.post("/products", response_model=AssetResponse, status_code=status.HTTP_201_CREATED,
             summary="Register an asset", dependencies=[Depends(get_current_user)])
def create_product(body: AssetCreate, db: Session = Depends(get_db)) -> AssetResponse:
    return service.create_asset(db, body)


@router.get("/products/{asset_id}", response_model=AssetResponse, summary="One asset with its current stock")
def get_product(asset_id: int, db: Session = Depends(get_db)) -> AssetResponse:
    return service.get_asset(db, asset_id)


@router.post("/orders/inbound", response_model=AssetEntryResponse, status_code=status.HTTP_201_CREATED,
             summary="Register a delivery (adds stock)")
def create_inbound(
    body: AssetEntryCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AssetEntryResponse:
    return service.create_entry(db, body, user.uuid)


@router.post("/orders/outbound", response_model=AssetExitResponse, status_code=status.HTTP_201_CREATED,
             summary="Register an allocation or consumption (removes stock)")
def create_outbound(
    body: AssetExitCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AssetExitResponse:
    return service.create_exit(db, body, user.uuid)


# Needs a login: orders can include the name of the employee who received the asset.
@router.get("/orders", response_model=list[InboundOrder | OutboundOrder],
            summary="All entries and exits with their asset", dependencies=[Depends(get_current_user)])
def list_orders(
    office: Office | None = Query(None, description="Valencia or Miami"),
    db: Session = Depends(get_db),
) -> list[InboundOrder | OutboundOrder]:
    return service.list_orders(db, office)
