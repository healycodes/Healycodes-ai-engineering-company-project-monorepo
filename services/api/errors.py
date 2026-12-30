"""App-wide error responses.

- Incident manager routes: validation errors are 400 with the field and a plain message.
- Other routes keep FastAPI's 422 detail list (their clients already read it).
- Supabase (inventory and telemetry) can't be reached: 503.
- Any unexpected exception: 500 with a generic message. Stack traces go to the server log only.
"""

from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError

from telemetry import events

log = logging.getLogger("nexova.api")

FIELD_NAMES = {
    "title": "Title",
    "description": "Description",
    "category": "Category",
    "origin": "Origin",
    "branch": "Branch",
    "status": "Status",
}


def _plain(err: dict) -> tuple[str, str]:
    loc = [str(p) for p in err.get("loc", ()) if p not in ("body", "query", "path")]
    field = loc[-1] if loc else "body"
    label = FIELD_NAMES.get(field, field.replace("_", " ").capitalize())
    kind = err.get("type", "")
    if kind == "missing" or (kind == "value_error" and "required" in str(err.get("msg", ""))):
        msg = f"{label} is required."
    elif kind == "literal_error":
        allowed = err.get("ctx", {}).get("expected", "")
        msg = f"{label} must be one of: {allowed}."
    elif kind == "string_too_long":
        msg = f"{label} is too long (max {err.get('ctx', {}).get('max_length')} characters)."
    elif kind == "extra_forbidden":
        msg = f"'{field}' is not a field you can set."
    elif kind in ("int_parsing", "int_type"):
        msg = f"{label} must be a number."
    elif kind == "json_invalid":
        field, msg = "body", "The request body is not valid JSON."
    else:
        msg = f"{label} is not valid."
    return field, msg


def _is_incident_manager(path: str) -> bool:
    return path.startswith("/api/incidents") and not path.startswith(("/api/incidents/analyze", "/api/incidents/results"))


def install(app: FastAPI) -> None:
    @app.exception_handler(RequestValidationError)
    async def validation(request: Request, exc: RequestValidationError):
        if request.url.path == "/inventory/products" and any(e["loc"][-1] == "current_stock" for e in exc.errors()):
            await run_in_threadpool(events.stock_sent_with_new_asset, request, exc.body)
        if not _is_incident_manager(request.url.path):
            return await request_validation_exception_handler(request, exc)
        errors = []
        for err in exc.errors():
            field, message = _plain(err)
            if not any(e["field"] == field for e in errors):
                errors.append({"field": field, "message": message})
        return JSONResponse(
            status_code=400,
            content={"detail": {"message": "Please check the highlighted fields.", "errors": errors}},
        )

    @app.exception_handler(OperationalError)
    async def database_down(request: Request, exc: OperationalError):
        log.error("Supabase unavailable on %s %s", request.method, request.url.path)
        area = request.url.path.split("/")[1]
        what = {"telemetry": "Telemetry", "rfp": "The list of proposal requests"}.get(area, "The inventory")
        return JSONResponse(
            status_code=503,
            content={"detail": f"{what} is not available right now. Please try again in a moment."},
        )

    @app.exception_handler(Exception)
    async def unexpected(request: Request, exc: Exception):
        log.exception("Unhandled error on %s %s", request.method, request.url.path)
        return JSONResponse(
            status_code=500,
            content={"detail": "Something went wrong on our side. Please try again in a moment."},
        )
