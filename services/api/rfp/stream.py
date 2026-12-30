"""Live notifications of new RFP tickets, with server-sent events (SSE).

    register_ticket() -> Redis channel -> one listener per API process -> every open dashboard

Redis is in the middle because the ticket can be registered by another process: a second copy
of the API or a worker. Each API process has one connection to Redis, however many dashboards
are open. Redis keeps nothing. What someone misses is read from the database when they come back.
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import AsyncIterator, Awaitable, Callable

import redis
import redis.asyncio

from rfp.schemas import TicketCreated
from task_queue import REDIS_URL

log = logging.getLogger("nexova.rfp")

CHANNEL = "nexova:rfp:tickets"
EVENT = "rfp_ticket_created"
KEEP_ALIVE = 15  # seconds. Proxies close a connection that is silent for longer (30 s in the backoffice)
MAX_WAITING = 100  # events that a slow dashboard can have pending

HEADERS = {
    # no-transform: the backoffice's server would compress the events, and keep them until it has enough.
    "Cache-Control": "no-cache, no-transform",
    "X-Accel-Buffering": "no",  # the same, for nginx
}


class StreamUnavailable(Exception):
    def __init__(self) -> None:
        super().__init__("Live notifications are not available right now.")


def publish(ticket: TicketCreated) -> None:
    """Announce a ticket. If Redis is down, the ticket is already saved and shows up on the next connection."""
    try:
        with redis.Redis.from_url(REDIS_URL, socket_connect_timeout=2, socket_timeout=2) as client:
            client.publish(CHANNEL, ticket.model_dump_json())
    except redis.RedisError as error:
        log.error("Ticket %s was not announced: %s", ticket.ticket_id, type(error).__name__)


def to_event(ticket: TicketCreated) -> str:
    """One event in SSE format. Its id is the ticket's: the browser sends back the last one it got."""
    return f"id: {ticket.ticket_id}\nevent: {EVENT}\ndata: {ticket.model_dump_json()}\n\n"


class Listener:
    """The API process's only subscription to Redis. It gives each ticket to every open dashboard."""

    def __init__(self) -> None:
        self._dashboards: set[asyncio.Queue] = set()
        self._task: asyncio.Task | None = None
        self._ready = asyncio.Event()

    @property
    def open_dashboards(self) -> int:
        return len(self._dashboards)

    async def join(self) -> asyncio.Queue:
        """Start to receive tickets. The queue gets a None when the dashboard has to connect again."""
        if self._task is None or self._task.done():
            self._ready.clear()
            self._task = asyncio.create_task(self._listen())
        try:
            await asyncio.wait_for(self._ready.wait(), timeout=3)
        except TimeoutError as error:
            raise StreamUnavailable from error
        queue: asyncio.Queue = asyncio.Queue(MAX_WAITING + 1)  # and one place for the None
        self._dashboards.add(queue)
        return queue

    def leave(self, queue: asyncio.Queue) -> None:
        self._dashboards.discard(queue)

    async def close(self) -> None:
        if self._task:
            self._task.cancel()
            await asyncio.gather(self._task, return_exceptions=True)

    async def _listen(self) -> None:
        """Ends when Redis fails. The next dashboard that connects starts it again."""
        client = redis.asyncio.Redis.from_url(REDIS_URL, socket_connect_timeout=2, health_check_interval=15)
        try:
            async with client.pubsub() as channel:
                await channel.subscribe(CHANNEL)
                async for message in channel.listen():
                    if message["type"] == "subscribe":
                        self._ready.set()
                    elif message["type"] == "message":
                        self._give(TicketCreated.model_validate_json(message["data"]))
        except (redis.RedisError, OSError) as error:
            log.error("Lost the connection to Redis: %s", type(error).__name__)
        finally:
            self._ready.clear()
            await client.aclose()
            # A ticket may have been lost, so they all connect again and ask for what they missed.
            # Last of all: whoever comes back at once has to find this task finished.
            for queue in list(self._dashboards):
                self._send_away(queue)

    def _give(self, ticket: TicketCreated) -> None:
        for queue in list(self._dashboards):
            if queue.qsize() >= MAX_WAITING:
                self._send_away(queue)
            else:
                queue.put_nowait(ticket)

    def _send_away(self, queue: asyncio.Queue) -> None:
        self.leave(queue)
        queue.put_nowait(None)


async def events(
    listener: Listener,
    queue: asyncio.Queue,
    missed: Callable[[], Awaitable[list[TicketCreated]]],
    until: float,
) -> AsyncIterator[str]:
    """The text of the stream: first what was missed, then each ticket when it arrives.

    `queue` is already receiving when the missed ones are read, so there is no gap between the two.
    It ends at `until`, when the session expires: the browser has to show a valid token again.
    """
    sent: set[str] = set()
    try:
        yield ": connected\n\n"
        for ticket in await missed():
            sent.add(ticket.ticket_id)
            yield to_event(ticket)
        while (left := until - time.time()) > 0:
            try:
                ticket = await asyncio.wait_for(queue.get(), timeout=min(KEEP_ALIVE, left))
            except TimeoutError:
                yield ": keep-alive\n\n"
                continue
            if ticket is None:
                return
            if ticket.ticket_id not in sent:  # it can be in both: the missed ones and the queue
                yield to_event(ticket)
    finally:
        listener.leave(queue)
