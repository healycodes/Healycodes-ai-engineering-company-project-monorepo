"""RFP tickets and their live notifications.

SQLite in memory and a small fake of Redis. With both real services:
    TEST_DATABASE_URL=postgresql://postgres:local@localhost:5432/postgres \
    TEST_REDIS_URL=redis://localhost:6379/15 uv run pytest tests/test_rfp.py
"""

import asyncio
import json
import os
import time

import pytest
from sqlalchemy.engine import make_url
from sqlmodel import Session, SQLModel, StaticPool, create_engine

import database
import models
from conftest import register_and_login
from rfp import service, stream
from rfp.schemas import RfpCreate, TicketCreated
from routers import rfp as router

TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL", "")
TEST_REDIS_URL = os.getenv("TEST_REDIS_URL", "")

NUBESOFT = {"client_name": "NubeSoft", "client_hq": "Miami", "services_requested": ["soporte"]}


@pytest.fixture
def engine(monkeypatch):
    if TEST_DATABASE_URL:
        url = make_url(TEST_DATABASE_URL)
        if url.host not in ("localhost", "127.0.0.1"):
            pytest.exit("TEST_DATABASE_URL must be a local database: these tests delete its tables.")
        engine = create_engine(url.set(drivername="postgresql+psycopg2"))
    else:
        engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    tables = [models.RfpTicket.__table__, models.Rfp.__table__]
    SQLModel.metadata.drop_all(engine, tables=tables)
    SQLModel.metadata.create_all(engine, tables=tables)
    monkeypatch.setenv("DATABASE_URL", "postgresql://not-used")
    monkeypatch.setattr(database, "get_engine", lambda: engine)
    monkeypatch.setattr(router, "get_engine", lambda: engine)
    monkeypatch.setattr("main.start_inventory", lambda with_seed: None)
    yield engine
    engine.dispose()


@pytest.fixture
def announced(monkeypatch):
    """What was sent to Redis."""
    sent = []
    monkeypatch.setattr(stream, "publish", sent.append)
    return sent


@pytest.fixture
def headers(engine, client):
    return register_and_login(client)


def ticket(number: int) -> TicketCreated:
    return TicketCreated(ticket_id=f"tkt_{number:04d}", rfp_id=f"rfp_{number:04d}", status="analyzing",
                         created_at="2026-07-24T14:32:00Z", **NUBESOFT)


def parse(text: str) -> dict:
    """One SSE event as {field: value}."""
    return dict(line.split(": ", 1) for line in text.strip().split("\n"))


class TestTickets:
    def test_a_new_ticket_is_saved_and_announced(self, client, headers, announced):
        body = {**NUBESOFT, "scope": "24/7 support, 12 agents", "deadline": "2027-02-01"}
        response = client.post("/rfp/tickets", json=body, headers=headers)
        assert response.status_code == 201
        saved = response.json()
        assert (saved["ticket_id"], saved["rfp_id"], saved["status"]) == ("tkt_0001", "rfp_0001", "analyzing")
        assert client.get("/rfp/tickets", headers=headers).json() == [saved]
        # Exactly the fields of the BRIEFING, without the content of the document.
        assert set(announced[0].model_dump()) == {
            "ticket_id", "rfp_id", "client_name", "client_hq", "services_requested", "status", "created_at"}

    def test_newest_first_and_with_a_limit(self, client, headers, announced):
        for name in ("A", "B", "C"):
            client.post("/rfp/tickets", json={**NUBESOFT, "client_name": name}, headers=headers)
        listed = client.get("/rfp/tickets?limit=2", headers=headers).json()
        assert [row["client_name"] for row in listed] == ["C", "B"]

    @pytest.mark.parametrize("change", [
        {"client_hq": "Paris"}, {"services_requested": []}, {"services_requested": ["ventas"]}, {"client_name": " "},
        {"status": "done"}])
    def test_data_that_is_not_in_the_briefing(self, client, headers, announced, change):
        assert client.post("/rfp/tickets", json={**NUBESOFT, **change}, headers=headers).status_code == 422
        assert announced == []

    def test_if_redis_is_down_the_ticket_is_saved_anyway(self, client, headers, monkeypatch):
        monkeypatch.setattr(stream, "REDIS_URL", "redis://127.0.0.1:1/0")
        assert client.post("/rfp/tickets", json=NUBESOFT, headers=headers).status_code == 201
        assert len(client.get("/rfp/tickets", headers=headers).json()) == 1

    def test_only_what_came_after(self, engine, announced):
        with Session(engine) as db:
            for _ in range(3):
                service.register_ticket(db, RfpCreate(**NUBESOFT))
            assert [t.ticket_id for t in service.tickets_after(db, 1)] == ["tkt_0002", "tkt_0003"]
            assert service.tickets_after(db, 3) == []


class FakeListener(stream.Listener):
    """No Redis: the test gives the tickets."""

    async def join(self):
        queue = asyncio.Queue()
        self._dashboards.add(queue)
        for item in self.waiting:
            queue.put_nowait(item)
        return queue


@pytest.fixture
def live(client):
    """Prepare what arrives while someone is connected. The None at the end closes the stream."""
    def prepare(*tickets):
        client.app.state.rfp_listener = FakeListener()
        client.app.state.rfp_listener.waiting = [*tickets, None]
        return client.app.state.rfp_listener
    return prepare


class TestStreamEndpoint:
    def test_headers_event_name_and_json(self, client, headers, live):
        live(ticket(341))
        response = client.get("/rfp/tickets/stream", headers=headers)
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/event-stream")
        assert response.headers["cache-control"] == "no-cache, no-transform"
        opening, event, rest = response.text.split("\n\n")
        assert opening == ": connected" and rest == ""
        event = parse(event)
        assert (event["id"], event["event"]) == ("tkt_0341", "rfp_ticket_created")
        assert json.loads(event["data"]) == {
            "ticket_id": "tkt_0341", "rfp_id": "rfp_0341", "client_name": "NubeSoft", "client_hq": "Miami",
            "services_requested": ["soporte"], "status": "analyzing", "created_at": "2026-07-24T14:32:00Z"}

    @pytest.mark.parametrize("bad", [{}, {"Authorization": "Bearer not-a-token"}])
    def test_without_a_valid_session_there_are_no_events(self, engine, client, live, bad):
        live(ticket(341))
        response = client.get("/rfp/tickets/stream", headers=bad)
        assert response.status_code == 401
        assert "NubeSoft" not in response.text

    def test_reconnecting_gets_what_was_missed_once(self, client, headers, announced, live):
        for _ in range(3):
            client.post("/rfp/tickets", json=NUBESOFT, headers=headers)
        live(announced[2], ticket(4))  # number 3 arrives while the missed ones are being read
        response = client.get("/rfp/tickets/stream", headers={**headers, "Last-Event-ID": "tkt_0001"})
        ids = [parse(event)["id"] for event in response.text.split("\n\n")[1:-1]]
        assert ids == ["tkt_0002", "tkt_0003", "tkt_0004"]

    def test_the_first_time_there_is_nothing_to_recover(self, client, headers, announced, live):
        client.post("/rfp/tickets", json=NUBESOFT, headers=headers)
        live()
        assert client.get("/rfp/tickets/stream", headers=headers).text == ": connected\n\n"

    def test_an_id_that_is_not_a_ticket(self, client, headers, live):
        live()
        assert client.get("/rfp/tickets/stream", headers={**headers, "Last-Event-ID": "5; DROP"}).status_code == 422

    def test_whoever_leaves_is_forgotten(self, client, headers, live):
        listener = live()
        client.get("/rfp/tickets/stream", headers=headers)
        assert listener.open_dashboards == 0

    def test_without_redis_it_says_so(self, client, headers, monkeypatch):
        monkeypatch.setattr(stream, "REDIS_URL", "redis://127.0.0.1:1/0")
        response = client.get("/rfp/tickets/stream", headers=headers)
        assert (response.status_code, response.json()) == (503, {"detail": "Live notifications are not available right now."})


async def nothing_missed():
    return []


class TestStream:
    def test_keep_alive_while_nothing_happens(self, monkeypatch):
        monkeypatch.setattr(stream, "KEEP_ALIVE", 0.01)

        async def run():
            texts = stream.events(stream.Listener(), asyncio.Queue(), nothing_missed, time.time() + 60)
            return [await anext(texts) for _ in range(3)]
        assert asyncio.run(run()) == [": connected\n\n", ": keep-alive\n\n", ": keep-alive\n\n"]

    def test_it_ends_when_the_session_expires(self):
        async def run():
            return [text async for text in stream.events(stream.Listener(), asyncio.Queue(), nothing_missed, time.time() - 1)]
        assert asyncio.run(run()) == [": connected\n\n"]

    def test_every_dashboard_gets_every_ticket_and_a_slow_one_does_not_block(self, monkeypatch):
        monkeypatch.setattr(stream, "MAX_WAITING", 2)

        async def run():
            listener = stream.Listener()
            slow, fast = asyncio.Queue(), asyncio.Queue()
            listener._dashboards |= {slow, fast}
            received = []
            for number in range(1, 5):
                listener._give(ticket(number))
                received.append((await fast.get()).ticket_id)
            return received, [slow.get_nowait() for _ in range(slow.qsize())], listener.open_dashboards
        received, slow, still_open = asyncio.run(run())
        assert received == ["tkt_0001", "tkt_0002", "tkt_0003", "tkt_0004"]
        assert slow[-1] is None and len(slow) == 3  # sent away: it connects again and asks for the rest
        assert still_open == 1


@pytest.mark.skipif(not TEST_REDIS_URL, reason="needs TEST_REDIS_URL")
def test_with_a_real_redis(monkeypatch):
    """From publish() to two dashboards, and away when the connection to Redis is lost."""
    monkeypatch.setattr(stream, "REDIS_URL", TEST_REDIS_URL)

    async def run():
        listener = stream.Listener()
        one, two = await listener.join(), await listener.join()
        await asyncio.to_thread(stream.publish, ticket(7))
        first = [(await asyncio.wait_for(queue.get(), 2)).ticket_id for queue in (one, two)]
        import redis
        redis.Redis.from_url(TEST_REDIS_URL).client_kill_filter(_type="pubsub")
        away = [await asyncio.wait_for(queue.get(), 5) for queue in (one, two)]
        again = await listener.join()
        await asyncio.to_thread(stream.publish, ticket(8))
        last = (await asyncio.wait_for(again.get(), 2)).ticket_id
        await listener.close()
        return first, away, last
    assert asyncio.run(run()) == (["tkt_0007", "tkt_0007"], [None, None], "tkt_0008")


@pytest.mark.skipif(not TEST_DATABASE_URL, reason="needs TEST_DATABASE_URL")
def test_tickets_registered_at_once_are_saved_in_order(engine, announced):
    from concurrent.futures import ThreadPoolExecutor

    def register(_):
        with Session(engine) as db:
            return service.register_ticket(db, RfpCreate(**NUBESOFT))
    with ThreadPoolExecutor(8) as pool:
        tickets = list(pool.map(register, range(24)))
    assert sorted(service.ticket_number(t.ticket_id) for t in tickets) == list(range(1, 25))
