"""Celery: the queue between the API (producer) and the worker (consumer). Ticket DEV-55.

    celery -A services.celery_app worker --loglevel=info      # the worker, from the repository root
    celery -A services.celery_app flower --port=5555          # monitoring, http://localhost:5555

The API only needs this file, to put messages in the queue. The work is in services/tasks.py.
REDIS_URL is the broker and the place of the results, for the API and for the workers.
"""

from __future__ import annotations

import logging
import os

from celery import Celery
from celery.signals import after_setup_logger, after_setup_task_logger

REDIS_URL = os.getenv("REDIS_URL", "").strip() or "redis://localhost:6379/0"

app = Celery("nexova", broker=REDIS_URL, backend=REDIS_URL, include=["services.tasks"])

app.conf.update(
    # Only JSON: a message can't run code when it is read.
    task_serializer="json", result_serializer="json", accept_content=["json"],
    timezone="UTC",

    # A message leaves the queue when the work is done, not when it is picked up. If the worker dies
    # halfway, the message goes back. So every task must be safe to repeat.
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,

    # No task can block a worker for ever: an error at 10 minutes, and the end of the process at 11.
    task_soft_time_limit=600,
    task_time_limit=660,

    task_track_started=True,  # without it, `started` would look like `pending`
    result_expires=24 * 3600,
    task_send_sent_event=True, worker_send_task_events=True,  # for Flower

    # Longer than the longest task and its waits: Redis gives a message to another worker after this time.
    broker_transport_options={"visibility_timeout": 3600, "socket_connect_timeout": 2, "socket_timeout": 5},
    result_backend_transport_options={"visibility_timeout": 3600},
    redis_socket_connect_timeout=2, redis_socket_timeout=5,
    broker_connection_retry_on_startup=True,
)


@after_setup_logger.connect
@after_setup_task_logger.connect
def _log_format(logger: logging.Logger, **_) -> None:
    for handler in logger.handlers:
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
