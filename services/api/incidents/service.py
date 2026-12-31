"""Service layer for the incident manager (TinyDB). Routes and the seed script call these."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import HTTPException, status
from tinydb import Query

from database import incidents_table, lock, seed_imports_table
from incident_analyzer.manager import BRANCHES, CATEGORIES, ORIGINS, STATUSES, transition_problem
from incidents.models import Incident, IncidentCreate, Summary

Q = Query()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _out(doc) -> Incident:
    return Incident(id=doc.doc_id, **{k: doc[k] for k in Incident.model_fields if k != "id"})


def create_incident(data: IncidentCreate) -> Incident:
    now = _now()
    with lock:
        new_id = incidents_table().insert({**data.model_dump(), "created_at": now, "updated_at": now})
        return _out(incidents_table().get(doc_id=new_id))


def list_incidents(status_: str | None = None, origin: str | None = None,
                   branch: str | None = None, category: str | None = None) -> list[Incident]:
    with lock:
        docs = incidents_table().all()
    wanted = {"status": status_, "origin": origin, "branch": branch, "category": category}
    result = [d for d in docs if all(v is None or d.get(k) == v for k, v in wanted.items())]
    # newest first
    return [_out(d) for d in sorted(result, key=lambda d: (d["created_at"], d.doc_id), reverse=True)]


def get_incident(incident_id: int) -> Incident:
    with lock:
        doc = incidents_table().get(doc_id=incident_id)
    if doc is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=f"Incident {incident_id} not found.")
    return _out(doc)


def change_status(incident_id: int, new_status: str) -> Incident:
    with lock:
        doc = incidents_table().get(doc_id=incident_id)
        if doc is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail=f"Incident {incident_id} not found.")
        problem = transition_problem(doc["status"], new_status)
        if problem:
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST,
                detail={"message": problem, "errors": [{"field": "status", "message": problem}]},
            )
        incidents_table().update({"status": new_status, "updated_at": _now()}, doc_ids=[incident_id])
        return _out(incidents_table().get(doc_id=incident_id))


def summary() -> Summary:
    """Totals by status, category, origin and branch. Every allowed value is listed, with 0 when empty."""
    with lock:
        docs = incidents_table().all()

    def count(field: str, values) -> dict[str, int]:
        totals = {v: 0 for v in values}
        for d in docs:
            totals[d[field]] = totals.get(d[field], 0) + 1
        return totals

    return Summary(
        total=len(docs),
        by_status=count("status", STATUSES),
        by_category=count("category", CATEGORIES),
        by_origin=count("origin", ORIGINS),
        by_branch=count("branch", BRANCHES),
    )


# ----------------------------------------------------------------- seed

def already_imported(ticket_id: str) -> bool:
    with lock:
        return seed_imports_table().contains(Q.ticket_id == ticket_id)


def get_imported_incident(ticket_id: str) -> Incident:
    """The incident that came from a ticket of the old system ("NXV-000482")."""
    with lock:
        row = seed_imports_table().get(Q.ticket_id == ticket_id)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=f"Ticket {ticket_id} not found.")
    return get_incident(row["incident_id"])


def insert_seed(ticket_id: str, fields: dict) -> int:
    """Insert one transformed CSV row and remember its ticket_id (not stored on the incident)."""
    with lock:
        new_id = incidents_table().insert(fields)
        seed_imports_table().insert({"ticket_id": ticket_id, "incident_id": new_id})
        return new_id
