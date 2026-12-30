"""What the agent can look up outside the documents: tickets and stock.

Each tool does one thing, only reads, and has a time limit. The data comes from the services
that the backoffice uses (incidents/service.py and inventory/service.py), read at that moment.
They run inside the API, whose endpoints already ask for a login, so there is no token to send.

A tool that can't answer raises ToolProblem, with the honest sentence for the person.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from typing import Annotated, TypeVar

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from database import get_engine, require_database
from incidents import service as incidents
from incidents.models import Branch, Category, Incident, Origin, Status
from inventory import service as inventory
from schemas import Office
from sqlmodel import Session

log = logging.getLogger("nexova.agent")
T = TypeVar("T")

TICKETS_TIMEOUT = 3.0  # seconds
STOCK_TIMEOUT = 4.0  # the inventory is in Supabase, a bit further
MAX_LISTED = 5

_threads = ThreadPoolExecutor(max_workers=8, thread_name_prefix="agent-tool")


class ToolProblem(Exception):
    """The tool has no answer. The message is for the person who asked."""


def _within(seconds: float, read: Callable[[], T], if_it_fails: str) -> T:
    """Run a read with a time limit. Any failure becomes the same honest sentence."""
    try:
        return _threads.submit(read).result(timeout=seconds)
    except ToolProblem:
        raise
    except Exception as error:  # also TimeoutError
        log.error("%s failed: %s", read.__qualname__.split(".")[0], type(error).__name__)
        raise ToolProblem(if_it_fails) from error


# --- Tickets ----------------------------------------------------------------

class TicketQuery(BaseModel):
    """One ticket by its number, or the ones that match the filters."""

    model_config = ConfigDict(extra="forbid")

    # The number of the incident manager (482), or the one of the old system (NXV-000482).
    ticket_id: Annotated[str, StringConstraints(pattern=r"^(\d{1,9}|NXV-\d{1,9})$")] | None = None
    status: Status | None = None
    category: Category | None = None
    source: Origin | None = None
    branch: Branch | None = None


class Ticket(BaseModel):
    """The title and the description stay out: they can have personal data, and this goes to an AI service."""

    ticket_id: int
    status: Status
    category: Category
    source: Origin
    branch: Branch
    created_at: datetime
    updated_at: datetime


class TicketResult(BaseModel):
    total: int
    tickets: list[Ticket] = Field(description=f"The newest ones, {MAX_LISTED} at most")


def _ticket(incident: Incident) -> Ticket:
    return Ticket(ticket_id=incident.id, source=incident.origin, **incident.model_dump(
        include={"status", "category", "branch", "created_at", "updated_at"}))


def look_up_tickets(query: TicketQuery) -> TicketResult:
    """Read tickets from the incident manager."""
    subject = f"the status of ticket {query.ticket_id}" if query.ticket_id else "the tickets"

    def read() -> TicketResult:
        if query.ticket_id is None:
            found = incidents.list_incidents(query.status, query.source, query.branch, query.category)
            return TicketResult(total=len(found), tickets=[_ticket(incident) for incident in found[:MAX_LISTED]])
        number = incidents.find_imported(query.ticket_id) if query.ticket_id.startswith("NXV-") else int(query.ticket_id)
        try:
            if number is None:
                raise HTTPException(404)
            return TicketResult(total=1, tickets=[_ticket(incidents.get_incident(number))])
        except HTTPException as error:
            raise ToolProblem(f"I couldn't find ticket {query.ticket_id} in the incident manager. Please check the number.") from error

    return _within(TICKETS_TIMEOUT, read, f"I couldn't confirm {subject} right now. Please check the incident manager.")


# --- Stock --------------------------------------------------------------------

class StockQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")

    product: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=100)]
    office: Office | None = None


class Product(BaseModel):
    name: str
    sku: str
    office: Office
    current_stock: int
    minimum_stock: int


class StockResult(BaseModel):
    products: list[Product]


def _words(text: str) -> set[str]:
    """"USB-C hubs" -> {"usb", "c", "hub"}. The final "s" goes, so a plural finds the singular."""
    return {word[:-1] if len(word) > 3 and word.endswith("s") else word for word in re.findall(r"[a-z0-9]+", text.lower())}


def look_up_stock(query: StockQuery) -> StockResult:
    """Read the stock of a product from the inventory."""
    def read() -> StockResult:
        require_database()
        with Session(get_engine()) as db:
            assets = inventory.list_assets(db, query.office)
        wanted = _words(query.product)
        found = [asset for asset in assets if wanted and wanted <= _words(f"{asset.name} {asset.sku}")]
        if not found:
            raise ToolProblem(f'I couldn\'t find "{query.product}" in the inventory. Please check the name.')
        return StockResult(products=[Product.model_validate(asset, from_attributes=True) for asset in found[:MAX_LISTED]])

    return _within(STOCK_TIMEOUT, read, f'I couldn\'t confirm the stock of "{query.product}" right now. Please check the inventory.')
