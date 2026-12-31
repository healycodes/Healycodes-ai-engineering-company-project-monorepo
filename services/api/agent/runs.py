"""Run the graph, and keep what happened in each run.

One SQLite file (AGENT_DB_PATH) has two things:
- the checkpoints of LangGraph: the state after every step, to look at a run or to continue it
- the traces: which steps ran, in what order, how long they took and what each one produced
"""

from __future__ import annotations

import json
import os
import sqlite3
import time
import uuid
from collections.abc import Iterator
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path
from threading import RLock
from typing import Any, Literal

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph.state import CompiledStateGraph
from pydantic import BaseModel

from agent.graph import build_graph

DEFAULT_PATH = Path(__file__).resolve().parents[1] / "data" / "agent.sqlite"
KEEP_DAYS = 30  # the questions can have a client's data, so they are not kept forever


class Step(BaseModel):
    node: str
    milliseconds: int
    produced: dict[str, Any]


class Trace(BaseModel):
    run_id: str
    user_uuid: str
    question: str
    started_at: datetime
    status: Literal["completed", "failed"]
    outcome: str | None = None
    answer: str | None = None
    sources: list[str] = []  # where it looked, in order: documents, tickets, stock
    steps: list[Step]
    failed_node: str | None = None
    error: str | None = None  # the kind of error, never its text


class RunFailed(Exception):
    """A step failed. The trace says which one."""

    def __init__(self, trace: Trace, cause: Exception) -> None:
        super().__init__(f"Run {trace.run_id} failed in {trace.failed_node}")
        self.trace, self.cause = trace, cause


class RunNotFound(Exception):
    pass


SOURCES = {"retrieve": "documents", "look_up_tickets": "tickets", "look_up_stock": "stock"}


def _summary(update: dict[str, Any]) -> dict[str, Any]:
    """What a step produced. The pieces of the documents are named, not copied. Live data is kept as it was then."""
    result = dict(update)
    if "context" in result:
        result["context"] = [
            c["text"] if c["source_document"] in ("incident-manager", "inventory")
            else f"{c['source_document']}#{c['chunk_index']} {c['section']}" for c in result["context"]]
    return result


class Agent:
    def __init__(self, path: Path | str) -> None:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(str(path), check_same_thread=False, timeout=10)
        self._lock = RLock()
        self._db.execute("PRAGMA journal_mode=WAL")
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS agent_traces (run_id TEXT PRIMARY KEY, started_at TEXT NOT NULL, trace TEXT NOT NULL)")
        self._db.commit()
        # A second connection to the same file: each one with its own lock.
        self.checkpoints = SqliteSaver(sqlite3.connect(str(path), check_same_thread=False, timeout=10))
        self.checkpoints.setup()
        self.graph: CompiledStateGraph = build_graph(self.checkpoints)

    # --- Running

    def ask(self, question: str, user_uuid: str) -> Trace:
        trace = Trace(run_id=str(uuid.uuid4()), user_uuid=user_uuid, question=question,
                      started_at=datetime.now(timezone.utc), status="failed", steps=[])
        self._delete_old()
        return self._run(trace, {"question": question})

    def resume(self, run_id: str) -> Trace:
        """Continue a failed run from the step that failed. The earlier ones are not repeated."""
        trace = self.get_trace(run_id)
        return trace if trace.status == "completed" else self._run(trace, None)

    def _run(self, trace: Trace, start: dict | None) -> Trace:
        config = {"configurable": {"thread_id": trace.run_id}}
        try:
            for node, update, milliseconds in self._steps(start, config):
                trace.steps.append(Step(node=node, milliseconds=milliseconds, produced=_summary(update)))
                if node in SOURCES:
                    trace.sources.append(SOURCES[node])
        except Exception as error:
            waiting = self.graph.get_state(config).next
            trace.failed_node, trace.error = (waiting[0] if waiting else None), type(error).__name__
            self._save(trace)
            raise RunFailed(trace, error) from error
        final = self.graph.get_state(config).values
        trace.status, trace.outcome, trace.answer = "completed", final["outcome"], final["answer"]
        trace.failed_node = trace.error = None
        self._save(trace)
        return trace

    def _steps(self, start: dict | None, config: dict) -> Iterator[tuple[str, dict, int]]:
        clock = time.perf_counter()
        # sync: each checkpoint is on the disk before the next step starts.
        for updates in self.graph.stream(start, config, stream_mode="updates", durability="sync"):
            now = time.perf_counter()
            for node, update in updates.items():
                yield node, update or {}, round((now - clock) * 1000)
            clock = time.perf_counter()

    # --- Traces

    def _save(self, trace: Trace) -> None:
        with self._lock, self._db:
            self._db.execute("INSERT OR REPLACE INTO agent_traces VALUES (?, ?, ?)",
                             (trace.run_id, trace.started_at.isoformat(), trace.model_dump_json()))

    def get_trace(self, run_id: str) -> Trace:
        with self._lock:
            row = self._db.execute("SELECT trace FROM agent_traces WHERE run_id = ?", (run_id,)).fetchone()
        if row is None:
            raise RunNotFound(run_id)
        return Trace.model_validate(json.loads(row[0]))

    def list_traces(self, limit: int = 20) -> list[Trace]:
        """The newest first."""
        with self._lock:
            rows = self._db.execute("SELECT trace FROM agent_traces ORDER BY started_at DESC LIMIT ?", (limit,)).fetchall()
        return [Trace.model_validate(json.loads(row[0])) for row in rows]

    def _delete_old(self) -> None:
        limit = (datetime.now(timezone.utc) - timedelta(days=KEEP_DAYS)).isoformat()
        with self._lock:
            old = [row[0] for row in self._db.execute("SELECT run_id FROM agent_traces WHERE started_at < ?", (limit,))]
            for run_id in old:
                self.checkpoints.delete_thread(run_id)
            with self._db:
                self._db.executemany("DELETE FROM agent_traces WHERE run_id = ?", [(run_id,) for run_id in old])


@lru_cache
def get_agent() -> Agent:
    """One for the whole API. main.py calls it when it starts, so a badly built graph stops it there."""
    return Agent(os.getenv("AGENT_DB_PATH") or DEFAULT_PATH)
