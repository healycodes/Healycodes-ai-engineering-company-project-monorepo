"""Status of the tasks that a worker does outside the API."""

from __future__ import annotations

import uuid
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

import task_queue
from auth.dependencies import get_current_user

router = APIRouter(prefix="/tasks", tags=["tasks"], dependencies=[Depends(get_current_user)])


class TaskStatus(BaseModel):
    task_id: str
    status: Literal["pending", "started", "success", "failure"]
    result: Any | None
    error: str | None


@router.get("/{task_id}", response_model=TaskStatus, summary="Status and result of a task")
def read_task(task_id: uuid.UUID) -> dict:
    """`pending` also means waiting for the next attempt. The result is kept for 24 hours."""
    try:
        found = task_queue.get_status(str(task_id))
    except task_queue.QueueUnavailable as error:
        raise HTTPException(503, detail=str(error)) from error
    if found is None:
        raise HTTPException(404, detail="There is no task with that id.")
    return found
