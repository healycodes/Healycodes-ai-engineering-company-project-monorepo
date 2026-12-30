"""Inventory rules and queries.

Stock is never written anywhere. It is always the sum of the entries minus the
sum of the exits, and the only way to change it is to add one of those records.
"""

from __future__ import annotations

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, func, select

from models import Asset, AssetEntry, AssetExit
from schemas import (
    AssetCreate,
    AssetEntryCreate,
    AssetEntryCreated,
    AssetExitCreate,
    AssetExitResponse,
    AssetResponse,
    AssetSummary,
    InboundOrder,
    Office,
    OutboundOrder,
)


def _assets_with_stock():
    """One query that returns every asset with its stock, so there is no query per asset (N+1).

    Entries and exits are added up separately before joining. Joining both tables
    directly would repeat rows and count the same units more than once.
    """
    entries = (
        select(AssetEntry.asset_id, func.sum(AssetEntry.quantity).label("total"))
        .group_by(AssetEntry.asset_id).subquery()
    )
    exits = (
        select(AssetExit.asset_id, func.sum(AssetExit.quantity).label("total"))
        .group_by(AssetExit.asset_id).subquery()
    )
    stock = func.coalesce(entries.c.total, 0) - func.coalesce(exits.c.total, 0)
    return (
        select(Asset, stock)
        .outerjoin(entries, entries.c.asset_id == Asset.id)
        .outerjoin(exits, exits.c.asset_id == Asset.id)
    )


def _asset_out(asset: Asset, stock: int) -> AssetResponse:
    return AssetResponse(**asset.model_dump(), current_stock=int(stock))


def _not_found(asset_id: int) -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, detail=f"Asset {asset_id} not found.")


def list_assets(db: Session, office: Office | None = None) -> list[AssetResponse]:
    query = _assets_with_stock().order_by(Asset.id)
    if office:
        query = query.where(Asset.office == office.value)
    return [_asset_out(asset, stock) for asset, stock in db.exec(query)]


def get_asset(db: Session, asset_id: int) -> AssetResponse:
    row = db.exec(_assets_with_stock().where(Asset.id == asset_id)).first()
    if row is None:
        raise _not_found(asset_id)
    return _asset_out(*row)


def create_asset(db: Session, data: AssetCreate) -> AssetResponse:
    """A new asset always starts with zero stock."""
    asset = Asset(**data.model_dump(mode="json"))
    db.add(asset)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, detail=f"SKU '{data.sku}' already exists.") from None
    db.refresh(asset)
    return _asset_out(asset, 0)


def _previous_unit_cost(db: Session, asset_id: int, supplier: str) -> float | None:
    average = db.exec(
        select(func.avg(AssetEntry.unit_cost))
        .where(AssetEntry.asset_id == asset_id)
        .where(func.lower(AssetEntry.supplier) == supplier.lower())
    ).one()
    return None if average is None else round(float(average), 4)


def create_entry(db: Session, data: AssetEntryCreate, user_uuid: str) -> AssetEntryCreated:
    if db.get(Asset, data.asset_id) is None:
        raise _not_found(data.asset_id)
    previous = _previous_unit_cost(db, data.asset_id, data.supplier)  # before adding this one
    entry = AssetEntry(**data.model_dump(mode="json"), user_uuid=user_uuid)
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return AssetEntryCreated(**entry.model_dump(), previous_unit_cost=previous)


def create_exit(db: Session, data: AssetExitCreate, user_uuid: str) -> AssetExitResponse:
    """Reject the exit before writing it if there is not enough stock."""
    # The lock makes a second exit for the same asset wait until this one is saved,
    # so two people can't take the last unit at the same time.
    asset = db.exec(select(Asset).where(Asset.id == data.asset_id).with_for_update()).first()
    if asset is None:
        raise _not_found(data.asset_id)
    available = get_asset(db, data.asset_id).current_stock
    if data.quantity > available:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            detail=f"Insufficient stock for asset '{asset.name}'. "
                   f"Available: {available}, requested: {data.quantity}.",
        )
    asset_exit = AssetExit(**data.model_dump(mode="json"), user_uuid=user_uuid)
    db.add(asset_exit)
    db.commit()
    db.refresh(asset_exit)
    return AssetExitResponse(**asset_exit.model_dump())


def list_orders(db: Session, office: Office | None = None) -> list[InboundOrder | OutboundOrder]:
    """Every entry and exit, newest first. Two queries in total, each one joined with its asset."""
    orders: list[InboundOrder | OutboundOrder] = []
    for table, schema in ((AssetEntry, InboundOrder), (AssetExit, OutboundOrder)):
        query = select(table, Asset).join(Asset, Asset.id == table.asset_id)
        if office:
            query = query.where(table.office == office.value)
        for order, asset in db.exec(query):
            orders.append(schema(**order.model_dump(), asset=AssetSummary(**asset.model_dump())))
    return sorted(orders, key=lambda order: (order.created_at, order.id), reverse=True)
