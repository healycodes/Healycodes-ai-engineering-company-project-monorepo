"""The tools of the agent, with a fake MCP server, and the path back when they fail.

The client that speaks with the server is tested in test_company_tools.py, and the server in mcps/company-tools/tests.
"""

import json
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from agent import company_tools, graph, plan, tools
from agent.company_tools import ToolRefused
from agent.graph import rag
from agent.plan import Plan, choose_sources
from agent.runs import Agent
from agent.tools import StockQuery, TicketQuery, ToolProblem, look_up_stock, look_up_tickets


def incident(number, status="open", branch="miami_office"):
    """As get_incident of the server returns it."""
    return {"id": number, "status": status, "category": "technical_failure", "origin": "customer", "branch": branch,
            "created_at": "2026-12-01T10:00:00Z", "updated_at": "2026-12-02T10:00:00Z"}


HUB = {"id": 1, "name": "USB-C Hub", "sku": "NXV-PER-002", "office": "Miami", "current_stock": 22, "minimum_stock": 5}


@pytest.fixture
def server(monkeypatch):
    """What the server was asked. Ticket 2 is in progress, and there are two open ones."""
    asked = []

    def call(name, arguments, seconds):
        asked.append((name, arguments))
        if name == "query_inventory":
            found = [HUB] if arguments["product"] == "hub" else []
            return {"total": len(found), "products": found}
        if name == "list_incidents":
            return {"total": 2, "incidents": [incident(3), incident(1)]}
        if arguments != {"incident_id": 2} and arguments != {"ticket_id": "NXV-000002"}:
            raise ToolRefused("INCIDENT_NOT_FOUND")
        return incident(2, "in_progress", "valencia_operations")
    monkeypatch.setattr(company_tools, "call", call)
    return asked


@pytest.fixture
def broken(monkeypatch):
    def prepare(error):
        def call(name, arguments, seconds):
            raise error
        monkeypatch.setattr(company_tools, "call", call)
    return prepare


class TestTickets:
    def test_the_contract_has_no_free_text(self, server):
        result = look_up_tickets(TicketQuery(ticket_id="2")).model_dump(mode="json")
        assert result["total"] == 1
        assert set(result["tickets"][0]) == {"ticket_id", "status", "category", "source", "branch", "created_at", "updated_at"}
        assert (result["tickets"][0]["status"], result["tickets"][0]["source"]) == ("in_progress", "customer")

    def test_filters_with_the_names_of_the_server(self, server):
        result = look_up_tickets(TicketQuery(status="open", source="customer"))
        assert (result.total, [ticket.ticket_id for ticket in result.tickets]) == (2, [3, 1])
        assert server == [("list_incidents", {"status": "open", "origin": "customer", "limit": 5})]

    def test_the_number_of_the_old_system_is_not_the_new_one(self, server):
        look_up_tickets(TicketQuery(ticket_id="NXV-000002"))
        look_up_tickets(TicketQuery(ticket_id="2"))
        assert server == [("get_incident", {"ticket_id": "NXV-000002"}), ("get_incident", {"incident_id": 2})]

    @pytest.mark.parametrize("number", ["482", "NXV-000482"])
    def test_one_that_does_not_exist(self, server, number):
        with pytest.raises(ToolProblem, match=f"couldn't find ticket {number}"):
            look_up_tickets(TicketQuery(ticket_id=number))

    @pytest.mark.parametrize("query", [{"ticket_id": "1; DROP"}, {"status": "closed"}, {"delete": True}])
    def test_only_what_the_contract_allows(self, query):
        with pytest.raises(ValidationError):
            TicketQuery(**query)

    @pytest.mark.parametrize("error", [TimeoutError(), OSError("refused by 10.0.0.7"), ToolRefused("SERVICE_UNAVAILABLE"),
                                       ToolRefused("INSUFFICIENT_SCOPE"), company_tools.NotConfigured("MCP_CLIENT_SECRET")])
    def test_any_failure_is_the_same_honest_sentence(self, broken, error):
        broken(error)
        with pytest.raises(ToolProblem) as problem:
            look_up_tickets(TicketQuery(ticket_id="2"))
        assert str(problem.value) == "I couldn't confirm the status of ticket 2 right now. Please check the incident manager."

    def test_the_limits_are_between_3_and_5_seconds(self):
        assert 3 <= tools.TICKETS_TIMEOUT <= 5 and 3 <= tools.STOCK_TIMEOUT <= 5


class TestStock:
    def test_the_units(self, server):
        found = look_up_stock(StockQuery(product="hub", office="Miami")).products
        assert [(p.name, p.current_stock, p.office.value) for p in found] == [("USB-C Hub", 22, "Miami")]
        assert server == [("query_inventory", {"product": "hub", "office": "Miami", "limit": 5})]

    def test_not_there(self, server):
        with pytest.raises(ToolProblem, match="couldn't find \"sofa\""):
            look_up_stock(StockQuery(product="sofa"))

    def test_a_failure(self, broken):
        broken(ToolRefused("SERVICE_UNAVAILABLE"))
        with pytest.raises(ToolProblem, match="couldn't confirm the stock"):
            look_up_stock(StockQuery(product="hub"))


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
    def ask(self, tmp_path, monkeypatch, server):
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

    def test_everything_in_order(self, ask):
        trace = ask(documents=True, ticket={"status": "open"}, stock={"product": "hub"})
        assert trace.sources == ["tickets", "stock", "documents"]
        assert "(status open): 2" in trace.answer and "22 units" in trace.answer and "6,200" in trace.answer

    def test_a_ticket_that_does_not_exist_is_not_given_to_the_model(self, ask, monkeypatch):
        monkeypatch.setattr(rag, "generate_answer", lambda question, context: pytest.fail("nothing to write about"))
        trace = ask(ticket={"ticket_id": "482"})
        assert trace.steps[-1].node == "explain_problem"
        assert (trace.status, trace.outcome) == ("completed", "not_confirmed")
        assert trace.answer == "I couldn't find ticket 482 in the incident manager. Please check the number."

    def test_if_a_tool_fails_the_rest_is_still_answered(self, ask, broken):
        broken(ConnectionError())
        trace = ask(documents=True, ticket={"ticket_id": "2"})
        assert trace.answer == ("6,200 USD\n\nI couldn't confirm the status of ticket 2 right now. "
                                "Please check the incident manager.")

    def test_it_only_uses_tools_that_read(self, ask, server):
        ask(ticket={"ticket_id": "2"})
        ask(ticket={"branch": "miami_office"}, stock={"product": "hub"})
        assert {name for name, _ in server} == {"get_incident", "list_incidents", "query_inventory"}
