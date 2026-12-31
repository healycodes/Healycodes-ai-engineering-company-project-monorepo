"""The tools. Their names, descriptions and schemas are all that another agent sees, so they are written for it."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Annotated, Literal

from fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import BaseModel, Field, StringConstraints

import auth
from company_api import CompanyApi
from problems import Code, Problem

# The same values as services/api/incidents/models.py and schemas.py. A test compares them.
Status = Literal["open", "in_progress", "resolved", "discarded"]
Origin = Literal["customer", "branch", "internal"]
Category = Literal["technical_failure", "process_error", "client_complaint", "candidate_issue",
                   "staff_issue", "sla_breach", "data_quality", "other"]
Branch = Literal["central", "valencia_operations", "miami_office", "remote"]
Office = Literal["Valencia", "Miami"]

INSTRUCTIONS = """\
Tools of Nexova Solutions, an HR consulting firm with offices in Valencia (Spain) and Miami (US).

What you can do:
- Incidents Manager (support tickets): check one ticket, list them, create one, and move its status.
- Inventory of the offices: check the stock of a product.

What you can't do:
- Change the inventory in any way. Every attempt answers INVENTORY_READ_ONLY.
- Read the title or the description of a ticket, because they can have personal data.
- Edit or delete a ticket. Only its status changes, and only as its lifecycle allows.

You only see the tools that the scopes of your token allow: incidents:read, incidents:write and inventory:read.
A failed call has isError true and a structured {"error": {"code", "message"}}. The codes are INSUFFICIENT_SCOPE,
VALIDATION_ERROR, UNKNOWN_TOOL, INVENTORY_READ_ONLY, INCIDENT_NOT_FOUND, INVALID_TRANSITION, SERVICE_UNAVAILABLE
(try again later) and INTERNAL_ERROR."""


class Incident(BaseModel):
    """The title and the description stay out: they can have personal data, and the reader is usually an AI."""

    id: int = Field(description="Number of the ticket in the Incidents Manager")
    status: Status
    category: Category
    origin: Origin = Field(description="Who reported it")
    branch: Branch
    created_at: datetime
    updated_at: datetime


class IncidentList(BaseModel):
    total: int = Field(description="How many match, also the ones that are not in `incidents`")
    incidents: list[Incident] = Field(description="The newest first")


class Product(BaseModel):
    id: int
    name: str
    sku: str
    office: Office
    current_stock: int = Field(description="Units now: entries minus exits")
    minimum_stock: int = Field(description="Below this number, more should be ordered")


class ProductList(BaseModel):
    total: int = Field(description="How many match, also the ones that are not in `products`")
    products: list[Product]


def words(text: str) -> set[str]:
    """"USB-C hubs" -> {"usb", "c", "hub"}. The final "s" goes, so a plural finds the singular."""
    return {word[:-1] if len(word) > 3 and word.endswith("s") else word for word in re.findall(r"[a-z0-9]+", text.lower())}


def _reads(title: str) -> ToolAnnotations:
    return ToolAnnotations(title=title, readOnlyHint=True, idempotentHint=True, openWorldHint=False)


def _writes(title: str, *, destructive: bool = False) -> ToolAnnotations:
    return ToolAnnotations(title=title, readOnlyHint=False, destructiveHint=destructive, idempotentHint=False, openWorldHint=False)


def register(mcp: FastMCP, api: CompanyApi) -> None:
    """The tag with ":" is the scope that the tool needs. guard.py checks it."""

    @mcp.tool(tags={auth.INCIDENTS_READ}, annotations=_reads("Check a ticket"))
    async def get_incident(
        incident_id: Annotated[int | None, Field(ge=1, description="Number of the ticket, for example 12")] = None,
        ticket_id: Annotated[str | None, StringConstraints(pattern=r"^NXV-\d{1,9}$"), Field(
            description="Code of the old ticket system, for example NXV-000482. It is NOT the same as incident_id 482")] = None,
    ) -> Incident:
        """Check the current status of one support ticket (incident) of Nexova.

        Give exactly one of the two arguments. The data is read at this moment. If there is no such ticket,
        the error is INCIDENT_NOT_FOUND: tell the person, and don't guess a status."""
        if (incident_id is None) == (ticket_id is None):
            raise Problem(Code.VALIDATION_ERROR, "Give incident_id or ticket_id, and only one of them.")
        found = await (api.get_imported_incident(ticket_id) if ticket_id else api.get_incident(incident_id))
        return Incident.model_validate(found)

    @mcp.tool(tags={auth.INCIDENTS_READ}, annotations=_reads("List and count tickets"))
    async def list_incidents(
        status: Status | None = None,
        category: Category | None = None,
        origin: Annotated[Origin | None, Field(description="Who reported it")] = None,
        branch: Branch | None = None,
        limit: Annotated[int, Field(ge=1, le=50, description="Most tickets to return. `total` counts them all")] = 10,
    ) -> IncidentList:
        """List or count the support tickets (incidents) of Nexova, the newest first.

        Every filter is optional, and together they mean "and". To know only how many there are, use `total`."""
        found = await api.list_incidents(status=status, category=category, origin=origin, branch=branch)
        return IncidentList(total=len(found), incidents=[Incident.model_validate(row) for row in found[:limit]])

    @mcp.tool(tags={auth.INCIDENTS_WRITE}, annotations=_writes("Create a ticket"))
    async def create_incident(
        title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)],
        description: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=5000), Field(
            description="What happens, and since when. Leave out names, phones and emails that are not needed")],
        category: Category,
        origin: Annotated[Origin, Field(description="Who reported it")],
        branch: Annotated[Branch, Field(description="Where it happens")],
    ) -> Incident:
        """Register a new support ticket (incident) in Nexova's Incidents Manager.

        It always starts with the status `open`. Calling it twice makes two tickets, so don't repeat a call that worked."""
        return Incident.model_validate(await api.create_incident(
            title=title, description=description, category=category, origin=origin, branch=branch))

    @mcp.tool(tags={auth.INCIDENTS_WRITE}, annotations=_writes("Change the status of a ticket", destructive=True))
    async def update_incident_status(
        incident_id: Annotated[int, Field(ge=1, description="Number of the ticket, for example 12")],
        status: Annotated[Status, Field(description="The new status")],
    ) -> Incident:
        """Move one support ticket (incident) along its lifecycle. Nothing else of a ticket can be changed.

        open -> in_progress or discarded. in_progress -> resolved or discarded. resolved and discarded are final and
        can't be undone. Any other change answers INVALID_TRANSITION, and the ticket stays as it was."""
        return Incident.model_validate(await api.change_status(incident_id, status))

    @mcp.tool(tags={auth.INVENTORY_READ}, annotations=_reads("Check the stock"))
    async def query_inventory(
        product: Annotated[str | None, StringConstraints(strip_whitespace=True, min_length=2, max_length=100), Field(
            description="Name or SKU, or a part: 'USB-C hub', 'NXV-PER-002'. Without it, all the products")] = None,
        office: Office | None = None,
        limit: Annotated[int, Field(ge=1, le=50, description="Most products to return. `total` counts them all")] = 10,
        operation: Annotated[str, Field(
            description="Always 'read'. Any other value is rejected with INVENTORY_READ_ONLY")] = "read",
    ) -> ProductList:
        """Check how many units of a product there are in Nexova's offices. READ-ONLY.

        This server can't create, edit, delete, add or remove stock. Any attempt answers INVENTORY_READ_ONLY and
        changes nothing. No results (`total` 0) means that there is no product with that name in that office."""
        wanted = words(product or "")
        found = [row for row in await api.list_products(office) if wanted <= words(f"{row['name']} {row['sku']}")]
        if product and not wanted:
            found = []
        return ProductList(total=len(found), products=[Product.model_validate(row) for row in found[:limit]])
