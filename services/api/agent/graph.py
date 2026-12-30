"""The agent as a graph: small steps, and explicit decisions between them.

    receive_question -> retrieve -> generate_answer
           |                |
     reject_question   no_information

retrieve() and generate_answer() are the ones of data/pipelines/rag.py. Nothing of the search
or of the writing is repeated here.
"""

from __future__ import annotations

import functools
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Literal, TypedDict

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

DATA = Path(__file__).resolve().parents[3] / "data"
if str(DATA) not in sys.path:
    sys.path.append(str(DATA))  # `pipelines` and `process`

from pipelines import rag  # noqa: E402

EMPTY_QUESTION = "Write a question first."
NO_INFORMATION = ("I don't have information about that in Nexova's documents. "
                  "Please check it with a senior account manager.")


class AgentState(TypedDict, total=False):
    """What the steps tell each other. There is no conversation history: each question stands alone."""

    question: str
    context: list[dict]  # pieces of the documents, as retrieve() returns them
    answer: str
    outcome: Literal["answered", "no_information", "invalid_question"]


# --- Nodes: each one does one thing ---------------------------------------

def receive_question(state: AgentState) -> AgentState:
    return {"question": " ".join(state["question"].split())}


def reject_question(state: AgentState) -> AgentState:
    return {"answer": EMPTY_QUESTION, "outcome": "invalid_question"}


def retrieve(state: AgentState) -> AgentState:
    with rag.friendly_errors():
        return {"context": rag.retrieve(state["question"], min_score=rag.MIN_SCORE)}


def generate_answer(state: AgentState) -> AgentState:
    with rag.friendly_errors():
        return {"answer": rag.generate_answer(state["question"], state["context"]), "outcome": "answered"}


def no_information(state: AgentState) -> AgentState:
    """No model here: with nothing to base an answer on, it could only guess."""
    return {"answer": NO_INFORMATION, "outcome": "no_information"}


# --- Decisions --------------------------------------------------------------

def after_question(state: AgentState) -> Literal["retrieve", "reject_question"]:
    return "retrieve" if state["question"] else "reject_question"


def after_retrieve(state: AgentState) -> Literal["generate_answer", "no_information"]:
    return "generate_answer" if state["context"] else "no_information"


# --- Build -------------------------------------------------------------------

class GraphError(Exception):
    """The graph is badly built. It stops the API when it starts, not when someone asks."""


def checked(node: Callable[[AgentState], AgentState]) -> Callable[[AgentState], AgentState]:
    """LangGraph ignores a result with a misspelled name. This makes it fail."""
    @functools.wraps(node)
    def run(state: AgentState) -> AgentState:
        update = node(state)
        if unknown := set(update) - set(AgentState.__annotations__):
            raise GraphError(f"{node.__name__} returned {sorted(unknown)}, which is not in AgentState")
        return update
    return run


def check_connections(graph: CompiledStateGraph) -> None:
    """LangGraph also accepts a node that nobody goes to, or with no way out. This makes it fail."""
    nodes = {START, END, *graph.builder.nodes}
    links = list(graph.builder.edges)
    for source, decisions in graph.builder.branches.items():
        for decision in decisions.values():
            links += [(source, target) for target in (decision.ends or {node: node for node in nodes}).values()]

    def reachable(start: str, pairs: list[tuple[str, str]]) -> set[str]:
        found, pending = {start}, [start]
        while pending:
            here = pending.pop()
            new = {target for source, target in pairs if source == here} - found
            found |= new
            pending += new
        return found

    if lost := nodes - reachable(START, links) - {END}:
        raise GraphError(f"Nobody goes to: {sorted(lost)}")
    if stuck := nodes - reachable(END, [(target, source) for source, target in links]):
        raise GraphError(f"No way to the end from: {sorted(stuck)}")


def build_graph(checkpointer: BaseCheckpointSaver | None = None) -> CompiledStateGraph:
    """Connect the steps, compile and check. Raises GraphError or ValueError if something is wrong."""
    graph = StateGraph(AgentState)
    for node in (receive_question, reject_question, retrieve, generate_answer, no_information):
        graph.add_node(node.__name__, checked(node))

    graph.add_edge(START, "receive_question")
    graph.add_conditional_edges("receive_question", after_question)
    graph.add_conditional_edges("retrieve", after_retrieve)
    for last in ("reject_question", "generate_answer", "no_information"):
        graph.add_edge(last, END)

    compiled = graph.compile(checkpointer=checkpointer)
    check_connections(compiled)
    return compiled
