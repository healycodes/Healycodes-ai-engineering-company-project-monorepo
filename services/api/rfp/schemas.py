"""What the API accepts and returns about RFP tickets. The names are the ones of the RFP BRIEFING."""

from __future__ import annotations

from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Department = Literal["seleccion", "capacitacion", "soporte"]
Status = Literal["analyzing", "discarded", "intake_complete", "drafting", "under_evaluation",
                 "needs_human_review", "waiting_for_approval", "done"]


class RfpCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    client_name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    client_hq: Literal["Spain", "Miami"]
    services_requested: list[Department] = Field(min_length=1, max_length=3)
    scope: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] | None = None
    deadline: date | None = None
    budget_range: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] | None = None
    departments_needed: list[Department] = Field(default=[], max_length=3)


class TicketCreated(BaseModel):
    """The data of the event rfp_ticket_created: enough to know what arrived, and nothing else."""

    ticket_id: str
    rfp_id: str
    client_name: str
    client_hq: str
    services_requested: list[Department]
    status: Status
    created_at: datetime


class Ticket(TicketCreated):
    scope: str | None
    deadline: date | None
    budget_range: str | None
    departments_needed: list[Department]
    updated_at: datetime
