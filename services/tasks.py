"""The tasks that the worker runs. The API never imports this file: it only knows their names.

Messages carry ids and never data. A task can be repeated without a second effect, because the
queue delivers again a message whose worker died.
"""

from __future__ import annotations

import logging
import os
import sys
import time
import uuid
from pathlib import Path
from typing import Any

import redis
from celery import Task
from celery.signals import worker_ready

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "data") not in sys.path:
    sys.path.append(str(ROOT / "data"))

if not os.getenv("DATABASE_URL"):
    from dotenv import load_dotenv

    load_dotenv(ROOT / "services/api/.env")

from pipelines import runs  # noqa: E402
from pipelines.db import get_engine  # noqa: E402

from services import dead_letters  # noqa: E402
from services.celery_app import REDIS_URL, app  # noqa: E402

MAX_RETRIES = 3
FIRST_WAIT = 10  # seconds. Each wait is double the one before: 10, 20 and 40

log = logging.getLogger("nexova.tasks")


def _redis() -> redis.Redis:
    return redis.Redis.from_url(REDIS_URL, socket_connect_timeout=2, socket_timeout=5)


class ResilientTask(Task):
    """Every task: retries with longer and longer waits, then the dead letter queue. Each attempt is logged."""

    max_retries = MAX_RETRIES

    def __call__(self, *args, **kwargs):
        attempt, started = self.request.retries + 1, time.monotonic()
        name = f"task={self.name} task_id={self.request.id} attempt={attempt}/{MAX_RETRIES + 1}"
        log.info("%s status=started", name)
        try:
            result = self.run(*args, **kwargs)
        except Exception as error:
            duration, message = time.monotonic() - started, f"{type(error).__name__}: {error}"
            if self.request.retries >= MAX_RETRIES:
                log.error("%s status=failure duration=%.2fs error=%s", name, duration, message)
                dead_letters.record(get_engine, _redis(), task_id=self.request.id, task_name=self.name,
                                    args=list(args), attempt=attempt, error=message)
                raise
            wait = FIRST_WAIT * 2 ** self.request.retries
            log.warning("%s status=retry duration=%.2fs next_try_in=%ds error=%s", name, duration, wait, message)
            raise self.retry(exc=error, countdown=wait)
        log.info("%s status=success duration=%.2fs", name, time.monotonic() - started)
        return result


@app.task(bind=True, base=ResilientTask, name="pipeline.run_weekly_performance")
def run_weekly_performance(self, run_id: str) -> dict[str, Any]:
    """Runs the weekly pipeline for a run that the API has already opened (reporting.pipeline_runs)."""
    from pipelines.pipeline import run_requested  # here, because Prefect takes seconds to load

    current = runs.run_to_continue(uuid.UUID(run_id))
    if current is None:
        # The work was finished, and only the confirmation of the message was lost.
        return {"run_id": run_id, "already_completed": True}
    return run_requested(current)


@worker_ready.connect
def _save_waiting_dead_letters(**_) -> None:
    try:
        saved = dead_letters.save_waiting(get_engine, _redis())
        if saved:
            log.info("%d dead letter(s) moved from Redis to the database", saved)
    except Exception as error:
        log.warning("Dead letters in Redis were not moved: %s", type(error).__name__)
    finally:
        get_engine.cache_clear()  # the processes of the worker open their own connections
