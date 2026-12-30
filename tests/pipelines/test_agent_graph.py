"""The agent's graph, its checkpoints and its traces, with a fake search and a fake model.

From the repository root: uv run --project services/api python -m pytest tests/pipelines/test_agent_graph.py
"""

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from langgraph.graph import END, START, StateGraph

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "services" / "api"), str(ROOT / "data")]

from agent import graph as agent_graph  # noqa: E402
from agent.plan import Plan  # noqa: E402
from agent.graph import AgentState, GraphError, build_graph, check_connections, checked, rag  # noqa: E402
from agent.runs import Agent, RunFailed, RunNotFound  # noqa: E402

CHUNK = {"source_document": "pricing-model", "section": "Corporate training", "chunk_index": 2, "text": "6,200 USD"}


@pytest.fixture
def calls(monkeypatch):
    """What the search and the model were asked."""
    made = []
    monkeypatch.setattr(agent_graph, "make_plan", lambda question: Plan(documents=True))
    monkeypatch.setattr(rag, "retrieve", lambda question, *, min_score: made.append(("retrieve", question)) or [CHUNK])
    monkeypatch.setattr(rag, "generate_answer", lambda question, context: made.append(("generate", context)) or "6,200 USD.")
    return made


@pytest.fixture
def agent(tmp_path):
    return Agent(tmp_path / "agent.sqlite")


def nodes(trace):
    return [step.node for step in trace.steps]


class TestPath:
    def test_the_context_goes_from_one_step_to_the_next(self, agent, calls):
        trace = agent.ask("  How much\n is it? ", "ana")
        assert nodes(trace) == ["receive_question", "choose_sources", "retrieve", "generate_answer"]
        assert calls == [("retrieve", "How much is it?"), ("generate", [CHUNK])]  # one search, not two
        assert (trace.status, trace.outcome, trace.answer) == ("completed", "answered", "6,200 USD.")

    def test_nothing_found(self, agent, calls, monkeypatch):
        monkeypatch.setattr(rag, "retrieve", lambda question, *, min_score: [])
        trace = agent.ask("The weather?", "ana")
        assert nodes(trace) == ["receive_question", "choose_sources", "retrieve", "no_information"]
        assert trace.answer == agent_graph.NO_INFORMATION and calls == []

    @pytest.mark.parametrize("question", ["", "  \n "])
    def test_empty_question(self, agent, calls, question):
        trace = agent.ask(question, "ana")
        assert nodes(trace) == ["receive_question", "reject_question"]
        assert trace.outcome == "invalid_question" and calls == []


class TestBuild:
    """A badly built graph fails before anyone asks."""

    def test_the_state_is_small(self):
        assert set(AgentState.__annotations__) == {
            "question", "plan", "pending", "context", "problems", "answer", "outcome"}

    def graph(self, *edges):
        graph = StateGraph(AgentState)
        for name in ("one", "two"):
            graph.add_node(name, lambda state: {})
        for start, end in edges:
            graph.add_edge(start, end)
        return graph.compile()

    def test_a_node_that_nobody_goes_to(self):
        with pytest.raises(GraphError, match=r"Nobody goes to: \['two'\]"):
            check_connections(self.graph((START, "one"), ("one", END), ("two", END)))

    def test_a_loop_with_no_way_out(self):
        with pytest.raises(GraphError, match="No way to the end"):
            check_connections(self.graph((START, "one"), ("one", "two"), ("two", "one")))

    def test_an_edge_to_a_node_that_does_not_exist(self):
        with pytest.raises(ValueError, match="unknown node"):
            self.graph((START, "one"), ("one", "three"))

    def test_a_misspelled_result(self):
        def retrieve(state):
            return {"contxt": []}
        with pytest.raises(GraphError, match=r"retrieve returned \['contxt'\]"):
            checked(retrieve)({"question": "?"})

    def test_the_real_one_is_right(self):
        build_graph()


class TestCheckpoints:
    def test_there_is_one_after_every_step(self, agent, calls):
        run = agent.ask("How much is it?", "ana")
        history = list(agent.graph.get_state_history({"configurable": {"thread_id": run.run_id}}))
        assert [state.next for state in reversed(history)] == [
            ("__start__",), ("receive_question",), ("choose_sources",), ("retrieve",), ("generate_answer",), ()]

    def test_a_failed_run_continues_where_it_stopped_even_after_a_restart(self, tmp_path, calls, monkeypatch):
        def fail(question, context):
            raise rag.Unavailable("The assistant is not available right now.")
        working = rag.generate_answer
        monkeypatch.setattr(rag, "generate_answer", fail)
        with pytest.raises(RunFailed) as failure:
            Agent(tmp_path / "agent.sqlite").ask("How much is it?", "ana")
        trace = failure.value.trace
        assert (trace.status, trace.failed_node, trace.error) == ("failed", "generate_answer", "Unavailable")

        monkeypatch.setattr(rag, "generate_answer", working)
        restarted = Agent(tmp_path / "agent.sqlite")
        resumed = restarted.resume(trace.run_id)
        assert (resumed.status, resumed.answer) == ("completed", "6,200 USD.")
        assert nodes(resumed) == ["receive_question", "choose_sources", "retrieve", "generate_answer"]
        assert [name for name, _ in calls] == ["retrieve", "generate"]  # the search was not repeated
        assert restarted.get_trace(trace.run_id) == resumed


class TestTraces:
    def test_it_can_be_read_later_and_names_the_documents_without_copying_them(self, agent, calls):
        run = agent.ask("How much is it?", "ana")
        saved = agent.get_trace(run.run_id)
        assert saved == run
        assert saved.sources == ["documents"]
        assert saved.steps[2].produced == {
            "context": ["pricing-model#2 Corporate training"], "pending": [], "problems": []}
        assert saved.steps[3].produced == {"answer": "6,200 USD.", "outcome": "answered"}

    def test_newest_first(self, agent, calls):
        runs = [agent.ask(question, "ana").run_id for question in ("one", "two", "three")]
        assert [trace.run_id for trace in agent.list_traces(2)] == [runs[2], runs[1]]

    def test_one_that_does_not_exist(self, agent):
        with pytest.raises(RunNotFound):
            agent.get_trace("nothing")

    def test_after_30_days_the_run_and_its_checkpoints_are_deleted(self, agent, calls):
        old = agent.ask("An old question", "ana")
        old.started_at = datetime.now(timezone.utc) - timedelta(days=31)
        agent._save(old)
        agent.ask("A new one", "ana")
        assert [trace.question for trace in agent.list_traces()] == ["A new one"]
        assert not agent.graph.get_state({"configurable": {"thread_id": old.run_id}}).values
