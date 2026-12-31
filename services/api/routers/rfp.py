"""RFP tickets: register, list and follow them live."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, status
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse
from sqlmodel import Session

from auth.dependencies import get_current_user, oauth2_scheme
from auth.security import access_token_expiry
from database import get_db, get_engine, require_database
from rfp import service, stream
from rfp.schemas import RfpCreate, Ticket, TicketCreated

router = APIRouter(prefix="/rfp", tags=["rfp"], dependencies=[Depends(get_current_user)])


@router.post("/tickets", response_model=Ticket, status_code=status.HTTP_201_CREATED, summary="Register an RFP")
def register_ticket(body: RfpCreate, db: Session = Depends(get_db)) -> Ticket:
    """Opens a ticket with status `analyzing` and announces it on `/rfp/tickets/stream`."""
    return service.register_ticket(db, body)


@router.get("/tickets", response_model=list[Ticket], summary="Latest RFP tickets, newest first")
def list_tickets(limit: Annotated[int, Query(ge=1, le=100)] = 20, db: Session = Depends(get_db)) -> list[Ticket]:
    return service.list_tickets(db, limit)


def _missed_since(number: int) -> list[TicketCreated]:
    # Its own short session. One from get_db() would stay open as long as the stream.
    with Session(get_engine()) as db:
        return [service.announcement(ticket) for ticket in service.tickets_after(db, number)]


@router.get("/tickets/stream", summary="New RFP tickets, live", response_class=StreamingResponse,
            dependencies=[Depends(require_database)],
            responses={200: {"content": {"text/event-stream": {}}, "description": "Events `rfp_ticket_created`"}})
async def follow_tickets(
    request: Request,
    token: str = Depends(oauth2_scheme),
    last_event_id: Annotated[str | None, Header(description="Last ticket received, like tkt_0341")] = None,
) -> StreamingResponse:
    """Server-sent events. With `Last-Event-ID`, it starts with the tickets registered after that one."""
    number = None
    if last_event_id:
        number = service.ticket_number(last_event_id)
        if number is None:
            raise HTTPException(422, detail="Last-Event-ID must be the id of a ticket, like tkt_0341.")
    listener: stream.Listener = request.app.state.rfp_listener
    try:
        queue = await listener.join()
    except stream.StreamUnavailable as error:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(error)) from error

    async def missed() -> list[TicketCreated]:
        return await run_in_threadpool(_missed_since, number) if number is not None else []

    return StreamingResponse(stream.events(listener, queue, missed, access_token_expiry(token)),
                             media_type="text/event-stream", headers=stream.HEADERS)
