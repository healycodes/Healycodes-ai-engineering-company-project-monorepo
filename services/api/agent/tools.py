"""What the agent can look up outside the documents: tickets and stock.

Each tool does one thing, only reads, and has a time limit. The data comes from the MCP server
mcps/company-tools (see company_tools.py), read at that moment. Nothing here reads the services of
the API directly, so there is one way to the data, with one set of permissions and one log.

A tool that can't answer raises ToolProblem, with the honest sentence for the person.
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Annotated

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, StringConstraints

from agent import company_tools
from incidents.models import Branch, Category, Origin, Status
from schemas import Office

log = logging.getLogger("nexova.agent")

TICKETS_TIMEOUT = 3.0  # seconds
STOCK_TIMEOUT = 4.0  # the inventory is in Supabase, a bit further
MAX_LISTED = 5


class ToolProblem(Exception):
    """The tool has no answer. The message is for the person who asked."""


def _call(name: str, arguments: dict, seconds: float, *, not_found: str, if_it_fails: str) -> dict:
    """Use a tool of the MCP server. Any failure becomes an honest sentence."""
    try:
        return company_tools.call(name, {key: value for key, value in arguments.items() if value is not None}, seconds)
    except company_tools.ToolRefused as refused:
        if refused.code == "INCIDENT_NOT_FOUND":
            raise ToolProblem(not_found) from refused
        log.error("%s was refused: %s", name, refused.code)
        raise ToolProblem(if_it_fails) from refused
    except Exception as error:  # also TimeoutError
        log.error("%s failed: %s", name, type(error).__name__)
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
    """The server doesn't send the title or the description: they can have personal data, and this goes to an AI service."""

    ticket_id: int = Field(validation_alias=AliasChoices("ticket_id", "id"))
    status: Status
    category: Category
    source: Origin = Field(validation_alias=AliasChoices("source", "origin"))
    branch: Branch
    created_at: datetime
    updated_at: datetime


class TicketResult(BaseModel):
    total: int
    tickets: list[Ticket] = Field(description=f"The newest ones, {MAX_LISTED} at most")


def look_up_tickets(query: TicketQuery) -> TicketResult:
    """Read tickets from the incident manager: get_incident or list_incidents of the server."""
    subject = f"the status of ticket {query.ticket_id}" if query.ticket_id else "the tickets"
    messages = {"not_found": f"I couldn't find ticket {query.ticket_id} in the incident manager. Please check the number.",
                "if_it_fails": f"I couldn't confirm {subject} right now. Please check the incident manager."}
    if number := query.ticket_id:
        which = {"ticket_id": number} if number.startswith("NXV-") else {"incident_id": int(number)}
        return TicketResult(total=1, tickets=[_call("get_incident", which, TICKETS_TIMEOUT, **messages)])
    found = _call("list_incidents", {"status": query.status, "category": query.category, "origin": query.source,
                                     "branch": query.branch, "limit": MAX_LISTED}, TICKETS_TIMEOUT, **messages)
    return TicketResult(total=found["total"], tickets=found["incidents"])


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


def look_up_stock(query: StockQuery) -> StockResult:
    """Read the stock of a product from the inventory: query_inventory of the server."""
    not_found = f'I couldn\'t find "{query.product}" in the inventory. Please check the name.'
    found = _call("query_inventory", {"product": query.product, "office": query.office and query.office.value, "limit": MAX_LISTED},
                  STOCK_TIMEOUT, not_found=not_found,
                  if_it_fails=f'I couldn\'t confirm the stock of "{query.product}" right now. Please check the inventory.')
    if not found["products"]:
        raise ToolProblem(not_found)
    return StockResult(products=found["products"])
