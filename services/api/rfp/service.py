"""Register and read RFP tickets (Supabase).

register_ticket() is the only way to create one. The agents that will read the PDFs have to use
it too, from the API or from a worker, so every new ticket is announced.
"""

from __future__ import annotations

import re

from sqlalchemy import text
from sqlmodel import Session, select

from models import Rfp, RfpTicket
from rfp import stream
from rfp.schemas import RfpCreate, Ticket, TicketCreated

LOCK = 5326  # any fixed number: it names the lock below


def ticket_number(ticket_id: str) -> int | None:
    """"tkt_0341" -> 341. None if it isn't the id of a ticket."""
    found = re.fullmatch(r"tkt_(\d{1,9})", ticket_id)
    return int(found[1]) if found else None


def _to_ticket(ticket: RfpTicket, rfp: Rfp) -> Ticket:
    return Ticket(
        ticket_id=f"tkt_{ticket.id:04d}", rfp_id=f"rfp_{rfp.id:04d}", status=ticket.status,
        created_at=ticket.created_at, updated_at=ticket.updated_at,
        **rfp.model_dump(exclude={"id"}),
    )


def register_ticket(db: Session, data: RfpCreate, raw_pdf_path: str | None = None) -> Ticket:
    """Save the request and its ticket, with status `analyzing`, and tell everyone who is watching."""
    if db.get_bind().dialect.name == "postgresql":
        # One at a time, so a ticket with a lower number is never saved after a higher one.
        # Whoever reconnects asks for "what came after 341", and could miss it.
        db.execute(text("SELECT pg_advisory_xact_lock(:lock)"), {"lock": LOCK})
    rfp = Rfp(**data.model_dump())
    db.add(rfp)
    db.flush()
    ticket = RfpTicket(rfp_id=rfp.id, raw_pdf_path=raw_pdf_path)
    db.add(ticket)
    db.commit()
    created = _to_ticket(ticket, rfp)
    # After the commit: nobody hears about a ticket that was not saved.
    stream.publish(announcement(created))
    return created


def announcement(ticket: Ticket) -> TicketCreated:
    return TicketCreated(**ticket.model_dump(include=set(TicketCreated.model_fields)))


def list_tickets(db: Session, limit: int) -> list[Ticket]:
    """The newest first."""
    rows = db.exec(select(RfpTicket, Rfp).join(Rfp, Rfp.id == RfpTicket.rfp_id).order_by(RfpTicket.id.desc()).limit(limit))
    return [_to_ticket(ticket, rfp) for ticket, rfp in rows]


def tickets_after(db: Session, number: int) -> list[Ticket]:
    """What was registered after a ticket, in order."""
    rows = db.exec(select(RfpTicket, Rfp).join(Rfp, Rfp.id == RfpTicket.rfp_id)
                   .where(RfpTicket.id > number).order_by(RfpTicket.id))
    return [_to_ticket(ticket, rfp) for ticket, rfp in rows]
