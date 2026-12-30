"""The tools of the agent, over the real ticket and inventory services, and the path back when they fail."""

import json
import time
from types import SimpleNamespace

import pytest
from pydantic import ValidationError
from sqlmodel import Session, SQLModel, StaticPool, create_engine

import database
import models
from agent import graph, plan, tools
from agent.graph import rag
from agent.plan import Plan, choose_sources
from agent.runs import Agent
from agent.tools import StockQuery, TicketQuery, ToolProblem, look_up_stock, look_up_tickets
from incidents import service as incidents
from incidents.models import IncidentCreate


@pytest.fixture
def tickets(tmp_path, monkeypatch):
    """Three real incidents: 1 and 3 in Miami, 2 in Valencia and in progress."""
    monkeypatch.setenv("INCIDENTS_DB_PATH", str(tmp_path / "incidents.json"))
    database.close_db()
    for branch in ("miami_office", "valencia_operations", "miami_office"):
        incidents.create_incident(IncidentCreate(title="Mr. Secret can't log in", description="Call 555-0100",
                                                 category="technical_failure", origin="customer", branch=branch))
    incidents.change_status(2, "in_progress")
    yield
    database.close_db()


@pytest.fixture
def stock(monkeypatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(engine, tables=[models.Asset.__table__, models.AssetEntry.__table__, models.AssetExit.__table__])
    with Session(engine) as db:
        db.add_all([models.Asset(id=1, name="USB-C Hub", sku="NXV-PER-002", category="peripherals", office="Miami"),
                    models.Asset(id=2, name="Ergonomic mouse", sku="NXV-PER-001", category="peripherals", office="Valencia"),
                    models.AssetEntry(asset_id=1, quantity=30, supplier="S", office="Miami", user_uuid="u"),
                    models.AssetExit(asset_id=1, quantity=8, exit_type="consumption", office="Miami", user_uuid="u")])
        db.commit()
    monkeypatch.setenv("DATABASE_URL", "postgresql://not-used")
    monkeypatch.setattr(tools, "get_engine", lambda: engine)


class TestTickets:
    def test_the_contract_has_no_free_text(self, tickets):
        result = look_up_tickets(TicketQuery(ticket_id="2")).model_dump(mode="json")
        assert result["total"] == 1
        assert set(result["tickets"][0]) == {"ticket_id", "status", "category", "source", "branch", "created_at", "updated_at"}
        assert (result["tickets"][0]["status"], result["tickets"][0]["source"]) == ("in_progress", "customer")

    def test_it_is_the_value_of_this_moment(self, tickets):
        incidents.change_status(2, "resolved")
        assert look_up_tickets(TicketQuery(ticket_id="2")).tickets[0].status == "resolved"

    def test_filters(self, tickets):
        result = look_up_tickets(TicketQuery(status="open", branch="miami_office"))
        assert (result.total, [ticket.ticket_id for ticket in result.tickets]) == (2, [3, 1])

    def test_the_number_of_the_old_system_is_not_the_new_one(self, tickets):
        row = incidents.get_incident(1).model_dump(mode="json", exclude={"id"})
        incidents.insert_seed("NXV-000002", {**row, "status": "discarded"})
        assert look_up_tickets(TicketQuery(ticket_id="NXV-000002")).tickets[0].status == "discarded"
        assert look_up_tickets(TicketQuery(ticket_id="2")).tickets[0].status == "in_progress"

    @pytest.mark.parametrize("number", ["482", "NXV-000482"])
    def test_one_that_does_not_exist(self, tickets, number):
        with pytest.raises(ToolProblem, match=f"couldn't find ticket {number}"):
            look_up_tickets(TicketQuery(ticket_id=number))

    @pytest.mark.parametrize("query", [{"ticket_id": "1; DROP"}, {"status": "closed"}, {"delete": True}])
    def test_only_what_the_contract_allows(self, query):
        with pytest.raises(ValidationError):
            TicketQuery(**query)

    def test_a_service_that_hangs(self, tickets, monkeypatch):
        monkeypatch.setattr(tools, "TICKETS_TIMEOUT", 0.05)
        monkeypatch.setattr(incidents, "get_incident", lambda number: time.sleep(1))
        start = time.perf_counter()
        with pytest.raises(ToolProblem, match="couldn't confirm the status of ticket 2 right now"):
            look_up_tickets(TicketQuery(ticket_id="2"))
        assert time.perf_counter() - start < 0.5

    def test_a_service_that_breaks_does_not_say_how(self, tickets, monkeypatch):
        def fail(number):
            raise OSError("/repo/data/incidents.json is broken")
        monkeypatch.setattr(incidents, "get_incident", fail)
        with pytest.raises(ToolProblem) as problem:
            look_up_tickets(TicketQuery(ticket_id="2"))
        assert "json" not in str(problem.value)

    def test_the_limits_are_between_3_and_5_seconds(self):
        assert 3 <= tools.TICKETS_TIMEOUT <= 5 and 3 <= tools.STOCK_TIMEOUT <= 5


class TestStock:
    @pytest.mark.parametrize("product", ["USB-C hub", "usb-c hubs", "NXV-PER-002"])
    def test_entries_minus_exits(self, stock, product):
        found = look_up_stock(StockQuery(product=product)).products
        assert [(p.name, p.current_stock, p.office.value) for p in found] == [("USB-C Hub", 22, "Miami")]

    def test_not_in_that_office(self, stock):
        with pytest.raises(ToolProblem, match="couldn't find \"USB-C hub\""):
            look_up_stock(StockQuery(product="USB-C hub", office="Valencia"))

    def test_without_a_database(self, monkeypatch):
        monkeypatch.setenv("DATABASE_URL", "")
        with pytest.raises(ToolProblem, match="couldn't confirm the stock"):
            look_up_stock(StockQuery(product="USB-C hub"))


@pytest.fixture
def replies(monkeypatch):
    """The model that decides gives these answers, in order."""
    def prepare(*texts):
        left, asked = list(texts), []

        def create(**call):
            asked.append(call)
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=left.pop(0)))])
        monkeypatch.setattr(plan.rag, "get_ai", lambda: SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create))))
        return asked
    return prepare


class TestPlan:
    def test_it_reads_the_decision(self, replies):
        replies('Sure: {"documents": true, "ticket": {"ticket_id": "15"}, "stock": null}')
        assert choose_sources("Is 15 resolved, and what is our guarantee?") == Plan(documents=True, ticket=TicketQuery(ticket_id="15"))

    @pytest.mark.parametrize("bad", ["I think documents", '{"documents": false}', '{"ticket": {"status": "closed"}}'])
    def test_a_second_chance(self, replies, bad):
        asked = replies(bad, '{"documents": false, "ticket": {"status": "resolved"}}')
        assert choose_sources("How many resolved?").ticket.status == "resolved"
        assert len(asked) == 2

    @pytest.mark.parametrize("shortened", ["NXV-000482", "000482", "482"])
    def test_the_code_of_the_old_system_stays_as_the_person_wrote_it(self, replies, shortened):
        replies(json.dumps({"ticket": {"ticket_id": shortened}}))
        assert choose_sources("Is nxv-000482 closed?").ticket.ticket_id == "NXV-000482"

    @pytest.mark.parametrize("question, office", [("Any hubs?", None), ("Any hubs in Miami?", "Miami")])
    def test_the_office_only_if_the_person_said_it(self, replies, question, office):
        replies('{"stock": {"product": "hub", "office": "Miami"}}')
        assert choose_sources(question).stock == StockQuery(product="hub", office=office)

    @pytest.mark.parametrize("question, number", [
        ("The status of my ticket?", "482"), ("The status of ticket 1482?", "482"), ("The status of NXV-000482?", "48"),
        ("The status of NXV-482?", "7")])
    def test_it_never_looks_up_a_number_that_the_person_did_not_write(self, replies, question, number):
        invented = json.dumps({"ticket": {"ticket_id": number}})
        replies(invented, invented)
        assert choose_sources(question) == Plan(documents=True)


class TestGraph:
    """From the decision to the answer. The model that writes repeats its context."""

    @pytest.fixture
    def ask(self, tmp_path, monkeypatch, tickets):
        agent = Agent(tmp_path / "agent.sqlite")
        monkeypatch.setattr(rag, "retrieve", lambda question, *, min_score: [
            {"source_document": "pricing-model", "section": "Training", "chunk_index": 2, "text": "6,200 USD"}])
        monkeypatch.setattr(rag, "generate_answer", lambda question, context: " / ".join(c["text"] for c in context))

        def run(**wanted):
            monkeypatch.setattr(graph, "make_plan", lambda question: Plan(**wanted))
            return agent.ask("A question", "ana")
        return run

    def test_only_the_tool(self, ask):
        trace = ask(ticket={"ticket_id": "2"})
        assert [step.node for step in trace.steps] == ["receive_question", "choose_sources", "look_up_tickets", "generate_answer"]
        assert trace.sources == ["tickets"]
        assert trace.answer.startswith("Ticket 2. Status: in progress. Category: technical failure. Source: customer. Branch: valencia")
        assert "can only read tickets" in trace.answer

    def test_only_the_documents(self, ask):
        assert ask(documents=True).sources == ["documents"]

    def test_everything_in_order(self, ask, stock):
        trace = ask(documents=True, ticket={"status": "open"}, stock={"product": "hub"})
        assert trace.sources == ["tickets", "stock", "documents"]
        assert "(status open): 2" in trace.answer and "22 units" in trace.answer and "6,200" in trace.answer

    def test_a_ticket_that_does_not_exist_is_not_given_to_the_model(self, ask, monkeypatch):
        monkeypatch.setattr(rag, "generate_answer", lambda question, context: pytest.fail("nothing to write about"))
        trace = ask(ticket={"ticket_id": "482"})
        assert trace.steps[-1].node == "explain_problem"
        assert (trace.status, trace.outcome) == ("completed", "not_confirmed")
        assert trace.answer == "I couldn't find ticket 482 in the incident manager. Please check the number."

    def test_if_a_tool_fails_the_rest_is_still_answered(self, ask, monkeypatch):
        def fail(number):
            raise ConnectionError
        monkeypatch.setattr(incidents, "get_incident", fail)
        trace = ask(documents=True, ticket={"ticket_id": "2"})
        assert trace.answer == ("6,200 USD\n\nI couldn't confirm the status of ticket 2 right now. "
                                "Please check the incident manager.")

    def test_nothing_is_changed(self, ask, tickets):
        before = [incident.model_dump() for incident in incidents.list_incidents()]
        ask(ticket={"ticket_id": "2"})
        ask(ticket={"branch": "miami_office"})
        assert [incident.model_dump() for incident in incidents.list_incidents()] == before
