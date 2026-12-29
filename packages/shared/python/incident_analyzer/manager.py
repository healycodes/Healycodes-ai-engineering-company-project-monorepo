"""Incident manager rules shared by scripts/seed_incidents.py and services/api.

Values come from incidents-manager/nexova-BRIEFING.md (Centralized Incident Manager).
The CSV seed reuses the analyzer's validate_row() and then maps each valid row
onto the manager's model, so both projects agree on which rows are valid.
"""

from __future__ import annotations

from datetime import datetime, timezone

from .core import validate_row

# ----------------------------------------------------------------- allowed values

STATUSES = ("open", "in_progress", "resolved", "discarded")
ORIGINS = ("customer", "branch", "internal")
CATEGORIES = (
    "technical_failure",
    "process_error",
    "client_complaint",
    "candidate_issue",
    "staff_issue",
    "sla_breach",
    "data_quality",
    "other",
)
# Database value -> display name (BRIEFING "Nexova Offices").
BRANCHES = {
    "central": "Central — Valencia HQ",
    "valencia_operations": "Valencia — Operations",
    "miami_office": "Miami Office",
    "remote": "Remote (no fixed office)",
}
CATEGORY_LABELS = {
    "technical_failure": "Technical failure",
    "process_error": "Process error",
    "client_complaint": "Client complaint",
    "candidate_issue": "Candidate issue",
    "staff_issue": "Staff issue",
    "sla_breach": "SLA breach",
    "data_quality": "Data quality",
    "other": "Other",
}
STATUS_LABELS = {"open": "Open", "in_progress": "In progress", "resolved": "Resolved", "discarded": "Discarded"}
ORIGIN_LABELS = {"customer": "Customer", "branch": "Branch", "internal": "Internal"}

# Lifecycle: resolved and discarded are final.
TRANSITIONS = {
    "open": ("in_progress", "discarded"),
    "in_progress": ("resolved", "discarded"),
    "resolved": (),
    "discarded": (),
}

TITLE_MAX = 120


def can_transition(current: str, new: str) -> bool:
    return new in TRANSITIONS.get(current, ())


def transition_problem(current: str, new: str) -> str | None:
    """Plain-language reason a status change isn't allowed, or None if it is."""
    if new == current:
        return f"The incident is already {STATUS_LABELS[current].lower()}."
    if not TRANSITIONS.get(current):
        return f"A {STATUS_LABELS[current].lower()} incident can't change status any more."
    if new not in TRANSITIONS[current]:
        allowed = " or ".join(STATUS_LABELS[s].lower() for s in TRANSITIONS[current])
        return f"An {STATUS_LABELS[current].lower()} incident can only move to {allowed}."
    return None


# ----------------------------------------------------------------- CSV -> model (seed)

CSV_STATUS_MAP = {"OPEN": "open", "CLOSED": "resolved", "DISCARDED": "discarded"}
CSV_CATEGORY_MAP = {
    "TECHNICAL": "technical_failure",
    "BILLING": "process_error",
    "ACCESS": "technical_failure",
    "HR_QUERY": "process_error",
    "COMPLAINT": "client_complaint",
}


class SeedRowError(ValueError):
    """A CSV row that can't become an incident (failed validation or can't be mapped)."""


def csv_row_to_incident(row: dict[str, str]) -> dict:
    """Validate one analyzer CSV row with the shared rules, then map it to the manager model.

    Returns the incident fields (without id). Raises SeedRowError with the reasons.
    `ticket_id` is only used for duplicate control and is not part of the result.
    """
    problems = validate_row(row)
    if problems:
        raise SeedRowError(", ".join(problems))
    description = (row.get("description") or "").strip()
    title = description[:TITLE_MAX].strip()
    if not title:
        raise SeedRowError("empty_description")
    status = CSV_STATUS_MAP.get((row.get("status") or "").strip())
    category = CSV_CATEGORY_MAP.get((row.get("category") or "").strip())
    if status is None or category is None:
        raise SeedRowError("unmapped_status_or_category")
    try:
        day = datetime.strptime((row.get("date") or "").strip(), "%Y-%m-%d")
    except ValueError as exc:
        raise SeedRowError("invalid_date") from exc
    created = day.replace(tzinfo=timezone.utc).isoformat()
    return {
        "title": title,
        "description": description,
        "category": category,
        "status": status,
        "origin": "customer",  # every historical row is a client report
        "branch": "central",  # the CSV has no office field
        "created_at": created,
        "updated_at": created,
    }
