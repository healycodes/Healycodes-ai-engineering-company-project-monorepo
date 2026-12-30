"""The two events that only the API can see: refused stock edits and refused permissions.

Telemetry must never break a request, so every error in here is logged and ignored.
"""

from __future__ import annotations

import logging
import re
import uuid
from datetime import datetime, timezone

from fastapi import HTTPException, Request
from fastapi.concurrency import run_in_threadpool

from auth.dependencies import get_current_user
from models import Asset
from telemetry import service
from telemetry.models import SCHEMA_VERSION, TelemetryEvent

log = logging.getLogger("nexova.telemetry")

UUID = re.compile(r"^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$")
CURRENCY = {"valencia": "EUR", "miami": "USD"}


def _header(request: Request, name: str) -> str | None:
    value = request.headers.get(name, "")
    return value if UUID.match(value) else None


def _user_uuid(request: Request) -> str:
    scheme, _, token = request.headers.get("authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not token:
        return "anonymous"
    try:
        return get_current_user(token).uuid
    except HTTPException:
        return "anonymous"


def _emit(request: Request, event_type: str, properties: dict) -> None:
    try:
        service.store_own(TelemetryEvent(
            eventId=str(uuid.uuid4()),
            timestamp=datetime.now(timezone.utc),
            sessionId=_header(request, "x-session-id") or "api-direct",
            userId=_user_uuid(request),
            event_type=event_type,
            schemaVersion=SCHEMA_VERSION,
            requestId=_header(request, "x-request-id") or str(uuid.uuid4()),
            properties=properties,
        ))
    except Exception:
        log.exception("Could not record %s", event_type)


def _whole_number(value: object) -> int | None:
    return value if type(value) is int else None


def direct_stock_edit_rejected(request: Request, *, status: int, quantity: object, asset: Asset | None) -> None:
    office = asset.office.lower() if asset else None
    _emit(request, "direct_stock_edit_rejected", {
        "office": office,
        "product_id": asset.id if asset else None,
        "product_category": asset.product_category if asset else None,
        "programme_id": asset.programme_id if asset else None,
        "quantity": _whole_number(quantity),
        "currency": CURRENCY.get(office),
        "method": request.method,
        "status": status,
    })


def stock_sent_with_new_asset(request: Request, body: object) -> None:
    """POST /inventory/products with current_stock. The asset doesn't exist, so it has no id."""
    body = body if isinstance(body, dict) else {}
    office = str(body.get("office", "")).lower()
    office = office if office in CURRENCY else None
    _emit(request, "direct_stock_edit_rejected", {
        "office": office, "product_id": None, "product_category": None, "programme_id": None,
        "quantity": _whole_number(body.get("current_stock")), "currency": CURRENCY.get(office),
        "method": request.method, "status": 422,
    })


async def watch_requests(request: Request, call_next):
    """Middleware: records every 403 given to a logged-in user."""
    response = await call_next(request)
    if response.status_code == 403 and request.headers.get("authorization"):
        endpoint = re.sub(r"/\d+", "/{id}", request.url.path)
        # Saving waits for the database, so it runs in a thread and other requests go on.
        await run_in_threadpool(_emit, request, "permission_denied", {"endpoint": endpoint, "method": request.method})
    return response
