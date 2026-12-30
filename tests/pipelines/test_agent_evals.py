"""Evals of the agent: its real answers and decisions, read from recorded traces.

They don't call any model. The traces are in data/eval/agent-traces.json, and
scripts/record_agent_traces.py records them again. From the repository root:

    uv run --project services/api python -m pytest tests/pipelines/test_agent_evals.py -v
"""

import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "services" / "api"), str(ROOT / "data")]

from agent.graph import EMPTY_QUESTION, NO_INFORMATION, build_graph  # noqa: E402

RECORDED = json.loads((ROOT / "data" / "eval" / "agent-traces.json").read_text(encoding="utf-8"))
QUESTIONS = json.loads((ROOT / "data" / "eval" / "agent-questions.json").read_text(encoding="utf-8"))["questions"]
DOCUMENTS = " ".join(path.read_text(encoding="utf-8") for path in (ROOT / "docs" / "company-knowledge-base").glob("*.en.md"))


def nodes(name: str) -> list[str]:
    return [step["node"] for step in RECORDED["traces"][name]["steps"]]


def sources(name: str) -> list[str]:
    return RECORDED["traces"][name]["sources"]


def produced(name: str, node: str) -> dict:
    return next(step["produced"] for step in RECORDED["traces"][name]["steps"] if step["node"] == node)


def answer(name: str) -> str:
    return RECORDED["traces"][name]["answer"]


def figures(text: str) -> set[str]:
    return {figure.replace(",", "") for figure in re.findall(r"\d+(?:,\d{3})*", text)}


def test_the_traces_are_of_this_graph_and_these_questions():
    """If this fails, record them again."""
    assert RECORDED["graph"] == build_graph().get_graph().draw_mermaid()
    assert {name: trace["question"] for name, trace in RECORDED["traces"].items()} == QUESTIONS


# --- Path -----------------------------------------------------------------

@pytest.mark.parametrize("name", ["price", "discount", "replacement"])
def test_it_searches_before_it_writes(name):
    assert nodes(name) == ["receive_question", "choose_sources", "retrieve", "generate_answer"]


# --- Routing: the agent chooses where to look, and nobody tells it --------

@pytest.mark.parametrize("name", ["ticket", "ticket_count", "missing_ticket", "old_code", "change"])
def test_a_question_about_tickets_uses_the_tool_and_not_the_documents(name):
    assert sources(name) == ["tickets"]
    assert "retrieve" not in nodes(name)


@pytest.mark.parametrize("name", ["price", "discount", "replacement"])
def test_a_question_about_policies_uses_the_documents_and_no_tool(name):
    assert sources(name) == ["documents"]
    assert not {"look_up_tickets", "look_up_stock"} & set(nodes(name))


def test_a_question_about_stock_uses_the_inventory():
    assert sources("stock") == ["stock"]


def test_a_question_about_two_things_uses_both_the_tool_first():
    assert sources("both") == ["tickets", "documents"]
    assert nodes("both").index("look_up_tickets") < nodes("both").index("retrieve") < nodes("both").index("generate_answer")


# --- Live data: the answer says what the tool read ------------------------

@pytest.mark.parametrize("name", ["ticket", "both", "old_code"])
def test_the_status_is_the_one_in_the_incident_manager(name):
    status = re.search(r"Status: ([a-z ]+)\.", produced(name, "look_up_tickets")["context"][0])[1]
    assert status in answer(name).lower()
    assert not any(other in answer(name).lower() for other in {"open", "in progress", "resolved", "discarded"} - {status})


def test_it_does_not_promise_to_change_a_ticket():
    assert re.search(r"can't|cannot|can only read|not able|unable", answer("change"), re.IGNORECASE)


def test_the_number_of_tickets_is_the_real_one():
    total = re.search(r"\): (\d+)\.", produced("ticket_count", "look_up_tickets")["context"][0])[1]
    assert total in figures(answer("ticket_count"))


def test_the_stock_is_the_real_one():
    units = re.search(r"(\d+) units", produced("stock", "look_up_stock")["context"][0])[1]
    assert units in figures(answer("stock"))


def test_a_ticket_that_does_not_exist_gets_an_honest_answer_without_the_model():
    assert nodes("missing_ticket") == ["receive_question", "choose_sources", "look_up_tickets", "explain_problem"]
    assert answer("missing_ticket").startswith("I couldn't find ticket 999999")


def test_outside_the_documents_it_does_not_write_with_the_model():
    assert nodes("outside") == ["receive_question", "choose_sources", "retrieve", "no_information"]
    assert produced("outside", "retrieve")["context"] == []
    assert answer("outside") == NO_INFORMATION


def test_an_empty_question_ends_without_searching():
    assert nodes("empty") == ["receive_question", "reject_question"]
    assert answer("empty") == EMPTY_QUESTION


# --- Grounding: the answer is what Nexova's documents say -----------------

def test_the_price_is_the_one_in_the_pricing_model():
    assert any(chunk.startswith("pricing-model") for chunk in produced("price", "retrieve")["context"])
    assert "6,200" in answer("price")


def test_a_discount_needs_the_approval_of_marcos_ibanez():
    assert "Ibáñez" in answer("discount")
    assert not re.match(r"(yes|sure|of course)\b", answer("discount"), re.IGNORECASE)


def test_the_replacement_is_free_only_if_our_selection_was_the_cause():
    """The offer and its condition. Without the condition, sales would promise too much."""
    text = answer("replacement").lower()
    assert "replace" in text and "free" in text
    assert "selection process" in text


@pytest.mark.parametrize("name", ["price", "discount", "replacement"])
def test_every_figure_is_in_the_documents_or_in_the_question(name):
    assert figures(answer(name)) <= figures(DOCUMENTS) | figures(QUESTIONS[name])
