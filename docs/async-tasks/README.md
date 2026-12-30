# Task queue

Ticket DEV-55. Long work leaves the API: it goes to a queue in Redis, and a separate process, the worker, does it.

```text
backoffice -> API -> Redis -> worker -> Supabase
              202     queue     result
```

| Piece | Where |
| --- | --- |
| Celery and its rules | [`services/celery_app.py`](../../services/celery_app.py) |
| The tasks | [`services/tasks.py`](../../services/tasks.py) |
| Dead letter queue | [`services/dead_letters.py`](../../services/dead_letters.py), table `dead_letter_tasks` |
| The API's side | [`services/api/task_queue.py`](../../services/api/task_queue.py), `GET /tasks/{task_id}` |

## Start and stop

**With Docker** (Redis, API, worker and Flower):

```bash
docker compose up                  # start everything
docker compose stop worker         # stop only the worker: it finishes what it is doing
docker compose start worker
docker compose logs -f worker
```

**Without Docker**, from the repository root, with Redis on port 6379:

```bash
uv run --project services/api celery -A services.celery_app worker --loglevel=info
uv run --project services/api celery -A services.celery_app flower --port=5555
```

Stop them with Ctrl+C, once: the worker finishes its task first. All of them read `REDIS_URL` (default `redis://localhost:6379/0`), and the worker also needs `DATABASE_URL`.

Flower is on http://localhost:5555. It has no login, so Docker opens it only to your own machine, and it doesn't start in production.

![Flower](./flower-tasks.png)

## What was moved to the queue

`POST /reporting/pipeline-runs`, the weekly pipeline. It is the slowest operation of the API: between 5 and 25 seconds. The next one, the technical report, takes about 2 and is cached. It already answered `202`, but it ran inside the API's process, so a restart of the API lost it.

```bash
POST /reporting/pipeline-runs   ->  202 {"task_id": "…", "run_id": "…", "status": "pending"}
GET  /tasks/{task_id}           ->  200 {"task_id": "…", "status": "success", "result": {…}, "error": null}
```

| `status` | Meaning |
| --- | --- |
| `pending` | In the queue, or waiting for its next attempt |
| `started` | A worker has it |
| `success` | Done. `result` has the summary |
| `failure` | It failed all its attempts, and it is in the dead letter queue |

An id that never existed is `404`. Results are kept for 24 hours. Without Redis, the API answers `503` and the rest of it still works.

## When something fails

- **Retries:** the first attempt and 3 more (`max_retries=3`), after 10, 20 and 40 seconds.
- **Dead letter queue:** after the last one, a row in `dead_letter_tasks` with `task_id`, attempt number, error and time. If the database is the problem, it waits in Redis until a worker starts again.
- **A worker that dies:** the message leaves the queue only when the work is done. If one process dies, another takes the message at once. If the whole worker is killed, Redis gives the message back after 1 hour.
- **Limits:** 10 minutes per task, and 11 for a process that doesn't answer.
- **Repeated messages** do nothing: the pipeline knows if that request was already completed.

Messages have only ids. The worker reads the rest from the database.

## Tests

```bash
TEST_DATABASE_URL=postgresql://postgres:local@localhost:5432/postgres \
  uv run --project services/api python -m pytest tests/workers     # real worker and Redis
cd services/api && uv run pytest tests/test_tasks.py               # the API's side
```
