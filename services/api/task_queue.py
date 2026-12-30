"""The API's side of the queue: it puts tasks in and asks how they are. It never runs them."""

from __future__ import annotations

import sys
import uuid
from functools import lru_cache
from pathlib import Path
from typing import Any

import redis
from celery.exceptions import CeleryError
from celery.result import AsyncResult
from kombu.exceptions import OperationalError as BrokerError

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))  # `services`

from services.celery_app import REDIS_URL, app  # noqa: E402

KNOWN_FOR = 24 * 3600  # as long as Celery keeps the results

# What a client needs to know. A task that waits for its next attempt is in the queue again.
STATUS = {"PENDING": "pending", "RECEIVED": "pending", "RETRY": "pending", "STARTED": "started",
          "SUCCESS": "success", "FAILURE": "failure", "REVOKED": "failure"}


class QueueUnavailable(Exception):
    def __init__(self) -> None:
        super().__init__("The task queue is not available right now. Please try again in a moment.")


@lru_cache
def _client() -> redis.Redis:
    return redis.Redis.from_url(REDIS_URL, socket_connect_timeout=2, socket_timeout=2)


def _key(task_id: str) -> str:
    return f"nexova:task:{task_id}"


def enqueue(name: str, *args: str) -> str:
    """Put a task in the queue and return its id. The arguments are ids, never data."""
    task_id = str(uuid.uuid4())
    try:
        # Celery says "pending" for any id, also for one that never existed. This note tells them apart.
        _client().set(_key(task_id), name, ex=KNOWN_FOR)
        app.send_task(name, args=args, task_id=task_id, retry=False)
    except (redis.RedisError, BrokerError, CeleryError, OSError) as error:
        raise QueueUnavailable from error
    return task_id


def get_status(task_id: str) -> dict[str, Any] | None:
    """Status and result of a task, or None if there is no such task."""
    try:
        if not _client().exists(_key(task_id)):
            return None
        meta = AsyncResult(task_id, app=app)._get_task_meta()
    except (redis.RedisError, BrokerError, OSError) as error:
        raise QueueUnavailable from error
    status = STATUS.get(meta["status"], "pending")
    return {
        "task_id": task_id,
        "status": status,
        "result": meta["result"] if status == "success" else None,
        # Only the type: the message can have details of the server. All of it is in the dead letter queue.
        "error": type(meta["result"]).__name__ if status == "failure" else None,
    }
