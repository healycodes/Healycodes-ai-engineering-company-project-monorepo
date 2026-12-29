"""Incident manager models. Allowed values come from the shared package (BRIEFING)."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from incident_analyzer.manager import TITLE_MAX

Status = Literal["open", "in_progress", "resolved", "discarded"]
Origin = Literal["customer", "branch", "internal"]
Category = Literal[
    "technical_failure", "process_error", "client_complaint", "candidate_issue",
    "staff_issue", "sla_breach", "data_quality", "other",
]
Branch = Literal["central", "valencia_operations", "miami_office", "remote"]


def _required_text(value: str) -> str:
    value = " ".join(value.split()) if "\n" not in value else value.strip()
    if not value:
        raise ValueError("required")
    return value


class IncidentCreate(BaseModel):
    """POST /api/incidents. id, created_at and updated_at are set by the system."""

    model_config = ConfigDict(extra="forbid")

    title: str = Field(..., max_length=TITLE_MAX, examples=["ATS not syncing candidates"])
    description: str = Field(..., max_length=5000, examples=["Since 9:00 new applications don't reach Workable."])
    category: Category
    origin: Origin
    branch: Branch
    status: Literal["open"] = Field("open", description="New incidents always start open")

    @field_validator("title", "description")
    @classmethod
    def not_blank(cls, value: str) -> str:
        return _required_text(value)


class StatusChange(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Status


class Incident(BaseModel):
    id: int
    title: str
    description: str
    category: Category
    status: Status
    origin: Origin
    branch: Branch
    created_at: datetime
    updated_at: datetime


class Summary(BaseModel):
    total: int
    by_status: dict[str, int]
    by_category: dict[str, int]
    by_origin: dict[str, int]
    by_branch: dict[str, int]
