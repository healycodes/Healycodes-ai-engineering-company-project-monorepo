"""Centralized incident manager: register, list, follow and summarise incidents.

Shares the /api/incidents prefix with the CSV analyzer (routes/incidents.py).
Every route needs a login token.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, status

from auth.dependencies import get_current_user
from incidents import service
from incidents.models import Branch, Category, Incident, IncidentCreate, Origin, Status, StatusChange, Summary

router = APIRouter(prefix="/api/incidents", dependencies=[Depends(get_current_user)], tags=["incident manager"])


@router.get("/summary", response_model=Summary, summary="Totals by status, category, origin and branch")
def get_summary() -> Summary:
    return service.summary()


@router.post("", response_model=Incident, status_code=status.HTTP_201_CREATED, summary="Register an incident")
def create(body: IncidentCreate) -> Incident:
    return service.create_incident(body)


@router.get("", response_model=list[Incident], summary="List incidents (newest first), optionally filtered")
def list_all(
    status_filter: Status | None = Query(None, alias="status"),
    origin: Origin | None = None,
    branch: Branch | None = None,
    category: Category | None = None,
) -> list[Incident]:
    return service.list_incidents(status_filter, origin, branch, category)


@router.get("/imported/{ticket_id}", response_model=Incident, summary="The incident that came from a ticket of the old system")
def get_imported(ticket_id: Annotated[str, Path(pattern=r"^NXV-\d{1,9}$", examples=["NXV-000482"])]) -> Incident:
    return service.get_imported_incident(ticket_id)


@router.get("/{incident_id}", response_model=Incident, summary="One incident")
def get_one(incident_id: int) -> Incident:
    return service.get_incident(incident_id)


@router.patch("/{incident_id}/status", response_model=Incident, summary="Move an incident along its lifecycle")
def update_status(incident_id: int, body: StatusChange) -> Incident:
    """open → in_progress | discarded; in_progress → resolved | discarded. Anything else is 400."""
    return service.change_status(incident_id, body.status)
