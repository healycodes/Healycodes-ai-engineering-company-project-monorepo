"""Supplier directory endpoints (FastAPI + TinyDB)."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from tinydb import Query as Where

from database import lock, suppliers_table
from schemas import Category, Country, RateUpdate, StatusUpdate, Supplier, SupplierCreate, SupplierStatus
from seed import to_document
from auth.dependencies import get_current_user  # every route in this module needs a valid token


router = APIRouter(prefix="/suppliers", dependencies=[Depends(get_current_user)], tags=["suppliers"])


def _out(doc) -> Supplier:
    return Supplier(id=doc.doc_id, **doc)


def _same_supplier(name: str, country: str):
    q = Where()
    return q.name.test(lambda v: v.lower() == name.lower()) & (q.country == country)


def _get_or_404(supplier_id: int):
    doc = suppliers_table().get(doc_id=supplier_id)
    if doc is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=f"Supplier {supplier_id} not found.")
    return doc


@router.post("", status_code=status.HTTP_201_CREATED, response_model=Supplier, summary="Register a supplier")
def create_supplier(body: SupplierCreate) -> Supplier:
    table = suppliers_table()
    with lock:
        duplicate = table.contains(_same_supplier(body.name, body.country.value))
        if duplicate:
            raise HTTPException(status.HTTP_409_CONFLICT,
                                detail=f"'{body.name}' is already registered for {body.country.value}.")
        new_id = table.insert(to_document(body))
        return _out(table.get(doc_id=new_id))


@router.get("", response_model=list[Supplier], summary="List suppliers, optionally filtered")
def list_suppliers(
    country: Country | None = Query(None, description="Spain or USA"),
    category: Category | None = Query(None, description="Only suppliers that provide this category"),
    status_filter: SupplierStatus | None = Query(None, alias="status", description="active or suspended"),
) -> list[Supplier]:
    with lock:
        docs = suppliers_table().all()
    result = []
    for doc in docs:
        if country and doc["country"] != country.value:
            continue
        if category and category.value not in doc["categories"]:
            continue
        if status_filter and doc["status"] != status_filter.value:
            continue
        result.append(_out(doc))
    return sorted(result, key=lambda s: s.id)


@router.get("/{supplier_id}", response_model=Supplier, summary="Supplier detail")
def get_supplier(supplier_id: int) -> Supplier:
    with lock:
        return _out(_get_or_404(supplier_id))


@router.patch("/{supplier_id}/rate", response_model=Supplier, summary="Update the monthly rate")
def update_rate(supplier_id: int, body: RateUpdate) -> Supplier:
    table = suppliers_table()
    with lock:
        _get_or_404(supplier_id)
        table.update(
            {"monthly_rate": body.monthly_rate,
             "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds")},
            doc_ids=[supplier_id],
        )
        return _out(table.get(doc_id=supplier_id))


@router.patch("/{supplier_id}/status", response_model=Supplier, summary="Activate or suspend")
def update_status(supplier_id: int, body: StatusUpdate) -> Supplier:
    table = suppliers_table()
    with lock:
        _get_or_404(supplier_id)
        table.update({"status": body.status.value}, doc_ids=[supplier_id])
        return _out(table.get(doc_id=supplier_id))


@router.delete("/{supplier_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Remove a supplier")
def delete_supplier(supplier_id: int) -> Response:
    table = suppliers_table()
    with lock:
        _get_or_404(supplier_id)
        table.remove(doc_ids=[supplier_id])
    return Response(status_code=status.HTTP_204_NO_CONTENT)
