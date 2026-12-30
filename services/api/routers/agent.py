"""Questions to the support agent, and the traces of its runs. The logic is in agent/."""

from __future__ import annotations

import logging
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field

from agent.graph import rag
from agent.runs import Agent, RunFailed, RunNotFound, Trace, get_agent
from auth.dependencies import get_current_user
from users.models import Role, User

log = logging.getLogger("nexova.agent")
router = APIRouter(prefix="/agent", tags=["agent"])

NOT_AVAILABLE = "The assistant is not available right now. Please try again in a moment."


class Question(BaseModel):
    question: str = Field(max_length=500)


class Answer(BaseModel):
    answer: str
    outcome: Literal["answered", "no_information", "not_confirmed"]
    sources: list[str] = Field(description="Where it looked, in order: documents, tickets, stock")
    run_id: str = Field(description="To look at the trace: GET /agent/runs/{run_id}")


@router.post("/query", response_model=Answer, summary="Ask the support agent")
def ask(body: Question, user: User = Depends(get_current_user), agent: Agent = Depends(get_agent)) -> Answer:
    try:
        run = agent.ask(body.question, user.uuid)
    except RunFailed as failure:
        log.error("%s: %s", failure, failure.trace.error)
        # Only the messages that rag.py writes for people. Any other error could show how the system is made.
        detail = str(failure.cause) if isinstance(failure.cause, rag.Unavailable) else NOT_AVAILABLE
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail=detail) from failure
    if run.outcome == "invalid_question":
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail=run.answer)
    return Answer(answer=run.answer, outcome=run.outcome, sources=run.sources, run_id=run.run_id)


def _manager(user: User = Depends(get_current_user)) -> User:
    if user.role not in (Role.ADMIN, Role.MANAGER):
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Only managers and admins can see all the runs.")
    return user


@router.get("/runs", response_model=list[Trace], summary="Latest runs, newest first", dependencies=[Depends(_manager)])
def list_runs(limit: Annotated[int, Query(ge=1, le=100)] = 20, agent: Agent = Depends(get_agent)) -> list[Trace]:
    return agent.list_traces(limit)


@router.get("/runs/{run_id}", response_model=Trace, summary="What the agent did in one run")
def get_run(run_id: str, user: User = Depends(get_current_user), agent: Agent = Depends(get_agent)) -> Trace:
    """Your own runs. Managers and admins can see everyone's."""
    try:
        run = agent.get_trace(run_id)
    except RunNotFound:
        run = None
    # The same answer for "it doesn't exist" and "it isn't yours".
    if run is None or (run.user_uuid != user.uuid and user.role not in (Role.ADMIN, Role.MANAGER)):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="There is no run with that id.")
    return run
