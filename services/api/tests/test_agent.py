"""POST /agent/query and the traces. The graph is tested in tests/pipelines/test_agent_graph.py."""

import pytest

from agent import graph
from agent.graph import rag
from agent.plan import Plan
from agent.runs import Agent, get_agent
from conftest import register_and_login
from database import users_table

CHUNK = {"source_document": "pricing-model", "section": "Corporate training", "chunk_index": 2, "text": "6,200 USD"}


@pytest.fixture
def ana(client, tmp_path, monkeypatch):
    agent = Agent(tmp_path / "agent.sqlite")
    client.app.dependency_overrides[get_agent] = lambda: agent
    monkeypatch.setattr(graph, "make_plan", lambda question: Plan(documents=True))
    monkeypatch.setattr(rag, "retrieve", lambda question, *, min_score: [CHUNK] if "cost" in question else [])
    monkeypatch.setattr(rag, "generate_answer", lambda question, context: "It starts at 6,200 USD.")
    yield register_and_login(client)
    client.app.dependency_overrides.clear()


def ask(client, headers, question="How much does it cost?"):
    return client.post("/agent/query", json={"question": question}, headers=headers)


def test_it_answers_and_says_where_the_trace_is(client, ana):
    body = ask(client, ana).json()
    assert (body["answer"], body["outcome"]) == ("It starts at 6,200 USD.", "answered")
    trace = client.get(f"/agent/runs/{body['run_id']}", headers=ana).json()
    assert [step["node"] for step in trace["steps"]] == ["receive_question", "choose_sources", "retrieve", "generate_answer"]
    assert body["sources"] == ["documents"]


def test_without_information_it_says_so(client, ana):
    response = ask(client, ana, "The weather?")
    assert (response.status_code, response.json()["outcome"]) == (200, "no_information")


@pytest.mark.parametrize("question", ["", "   ", "x" * 501])
def test_questions_that_are_not_valid(client, ana, question):
    assert ask(client, ana, question).status_code == 422


@pytest.mark.parametrize("error, message", [
    (rag.Unavailable("Please ask it in another way."), "Please ask it in another way."),
    (RuntimeError("password=1234 at /repo/secret.py"), "The assistant is not available right now. Please try again in a moment.")])
def test_a_step_that_fails(client, ana, monkeypatch, error, message):
    def fail(question, context):
        raise error
    monkeypatch.setattr(rag, "generate_answer", fail)
    response = ask(client, ana)
    assert (response.status_code, response.json()) == (503, {"detail": message})


def test_it_needs_a_session(client, ana):
    for response in (ask(client, {}), client.get("/agent/runs"), client.get("/agent/runs/x")):
        assert response.status_code == 401


def test_each_person_sees_their_own_runs_and_a_manager_sees_all(client, ana):
    run_id = ask(client, ana).json()["run_id"]
    other = register_and_login(client, "other@nexova.dev")
    assert client.get(f"/agent/runs/{run_id}", headers=other).status_code == 404
    assert client.get("/agent/runs", headers=other).status_code == 403
    users_table().update({"role": "manager"}, lambda user: user["email"] == "other@nexova.dev")
    assert client.get(f"/agent/runs/{run_id}", headers=other).status_code == 200
    assert [run["run_id"] for run in client.get("/agent/runs", headers=other).json()] == [run_id]
