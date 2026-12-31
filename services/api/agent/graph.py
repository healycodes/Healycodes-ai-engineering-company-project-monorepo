"""The agent as a graph: small steps, and explicit decisions between them.

    receive_question -> choose_sources -> look_up_tickets, look_up_stock, retrieve -> generate_answer
           |                              (only the ones in the plan, one by one)         no_information
     reject_question                                                                     explain_problem

retrieve() and generate_answer() are the ones of data/pipelines/rag.py, and the tools are the ones of
the MCP server mcps/company-tools. Nothing of that is repeated here.
"""

from __future__ import annotations

import functools
import sys
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Literal, TypedDict

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

DATA = Path(__file__).resolve().parents[3] / "data"
if str(DATA) not in sys.path:
    sys.path.append(str(DATA))  # `pipelines` and `process`

from agent import tools  # noqa: E402
from agent.plan import Plan, choose_sources as make_plan  # noqa: E402
from agent.tools import Ticket, ToolProblem  # noqa: E402
from pipelines import rag  # noqa: E402

EMPTY_QUESTION = "Write a question first."
NO_INFORMATION = ("I don't have information about that in Nexova's documents. "
                  "Please check it with a senior account manager.")

Source = Literal["look_up_tickets", "look_up_stock", "retrieve"]


class AgentState(TypedDict, total=False):
    """What the steps tell each other. There is no conversation history: each question stands alone."""

    question: str
    plan: dict  # agent.plan.Plan: what to look up, and where
    pending: list[Source]  # the sources of the plan that are still to do
    context: list[dict]  # pieces of the documents, as retrieve() returns them, and what the tools found
    problems: list[str]  # what a tool couldn't confirm, in words for the person
    answer: str
    outcome: Literal["answered", "no_information", "not_confirmed", "invalid_question"]


# --- Nodes: each one does one thing ---------------------------------------

def receive_question(state: AgentState) -> AgentState:
    return {"question": " ".join(state["question"].split())}


def reject_question(state: AgentState) -> AgentState:
    return {"answer": EMPTY_QUESTION, "outcome": "invalid_question"}


def choose_sources(state: AgentState) -> AgentState:
    with rag.friendly_errors():
        plan = make_plan(state["question"])
    # The tools first: they are fast, and what they find is what the person is waiting for.
    wanted: dict[Source, object] = {"look_up_tickets": plan.ticket, "look_up_stock": plan.stock, "retrieve": plan.documents}
    return {"plan": plan.model_dump(mode="json", exclude_none=True), "context": [], "problems": [],
            "pending": [source for source, needed in wanted.items() if needed]}


def _done(state: AgentState, found: list[dict], problem: str | None = None) -> AgentState:
    """What a source found, added to the rest, and one source less to do."""
    return {"context": state["context"] + found, "pending": state["pending"][1:],
            "problems": state["problems"] + ([problem] if problem else [])}


# Without it, "close ticket 12" gets a "done!" from the model.
READ_ONLY = "The assistant can only read tickets. It can't change, close or create them: that is done in the incident manager."


def _day(moment: datetime) -> str:
    return f"{moment.day} {moment:%B %Y}"


def _ticket_text(ticket: Ticket) -> str:
    return (f"Ticket {ticket.ticket_id}. Status: {ticket.status}. Category: {ticket.category}. Source: {ticket.source}. "
            f"Branch: {ticket.branch}. Opened on {_day(ticket.created_at)}. Last change on {_day(ticket.updated_at)}."
            ).replace("_", " ")


def look_up_tickets(state: AgentState) -> AgentState:
    query = Plan.model_validate(state["plan"]).ticket
    try:
        result = tools.look_up_tickets(query)
    except ToolProblem as problem:
        return _done(state, [], str(problem))
    lines = [_ticket_text(ticket) for ticket in result.tickets]
    if not query.ticket_id:
        filters = ", ".join(f"{name} {value}" for name, value in query.model_dump(exclude_none=True).items()).replace("_", " ")
        lines.insert(0, f"Tickets that match ({filters or 'all of them'}): {result.total}." + (" The newest ones:" if lines else ""))
    return _done(state, [{"source_document": "incident-manager", "section": "Live data, read now", "chunk_index": 0,
                          "text": "\n".join([*lines, READ_ONLY])}])


def look_up_stock(state: AgentState) -> AgentState:
    try:
        result = tools.look_up_stock(Plan.model_validate(state["plan"]).stock)
    except ToolProblem as problem:
        return _done(state, [], str(problem))
    lines = [f"{p.name} ({p.sku}), {p.office.value} office: {p.current_stock} units in stock."
             for p in result.products]
    return _done(state, [{"source_document": "inventory", "section": "Live data, read now", "chunk_index": 0,
                          "text": "\n".join(lines)}])


def retrieve(state: AgentState) -> AgentState:
    with rag.friendly_errors():
        return _done(state, rag.retrieve(state["question"], min_score=rag.MIN_SCORE))


def generate_answer(state: AgentState) -> AgentState:
    with rag.friendly_errors():
        answer = rag.generate_answer(state["question"], state["context"])
    # What a tool couldn't confirm is said as it is. The model doesn't get to fill the gap.
    return {"answer": "\n\n".join([answer, *state["problems"]]), "outcome": "answered"}


def explain_problem(state: AgentState) -> AgentState:
    """A tool had no answer, and there is nothing else to say. No model here either."""
    return {"answer": "\n\n".join(state["problems"]), "outcome": "not_confirmed"}


def no_information(state: AgentState) -> AgentState:
    """No model here: with nothing to base an answer on, it could only guess."""
    return {"answer": NO_INFORMATION, "outcome": "no_information"}


# --- Decisions --------------------------------------------------------------

def after_question(state: AgentState) -> Literal["choose_sources", "reject_question"]:
    return "choose_sources" if state["question"] else "reject_question"


def next_step(state: AgentState) -> Literal[
        "look_up_tickets", "look_up_stock", "retrieve", "generate_answer", "explain_problem", "no_information"]:
    """The next source of the plan. With all of them done, how to answer with what there is."""
    if state["pending"]:
        return state["pending"][0]
    if state["context"]:
        return "generate_answer"
    return "explain_problem" if state["problems"] else "no_information"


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
    for node in (receive_question, reject_question, choose_sources, look_up_tickets, look_up_stock, retrieve,
                 generate_answer, explain_problem, no_information):
        graph.add_node(node.__name__, checked(node))

    graph.add_edge(START, "receive_question")
    graph.add_conditional_edges("receive_question", after_question)
    for ready in ("choose_sources", "look_up_tickets", "look_up_stock", "retrieve"):
        graph.add_conditional_edges(ready, next_step)
    for last in ("reject_question", "generate_answer", "explain_problem", "no_information"):
        graph.add_edge(last, END)

    compiled = graph.compile(checkpointer=checkpointer)
    check_connections(compiled)
    return compiled
