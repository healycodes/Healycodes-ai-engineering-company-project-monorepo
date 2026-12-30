"""The worker (services/tasks.py) as a real process, with a real Redis and PostgreSQL.

    TEST_DATABASE_URL=postgresql://postgres:local@localhost:5432/postgres \\
      uv run --project services/api python -m pytest tests/workers

Skipped without TEST_DATABASE_URL or without redis-server installed. Use a throwaway local
database: they delete tables.
"""

import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import time
import uuid
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "data")]
URL = os.getenv("TEST_DATABASE_URL", "")

pytestmark = pytest.mark.skipif(not (URL.startswith("postgresql") and shutil.which("redis-server")),
                                reason="needs PostgreSQL and redis-server")

# Tasks for the tests, next to the real ones. They write one line each time they run.
EXTRA = '''
import os, time
import services.tasks as real
real.FIRST_WAIT = 1

@real.app.task(bind=True, base=real.ResilientTask, name="test.ok")
def ok(self, path):
    open(path, "a").write("x\\n")
    return {"done": True}

@real.app.task(bind=True, base=real.ResilientTask, name="test.fails")
def fails(self, path, times):
    open(path, "a").write(f"{time.time()}\\n")
    if self.request.retries < int(times):
        raise RuntimeError("provider down postgresql://user:secret@host")
    return "recovered"

@real.app.task(bind=True, base=real.ResilientTask, name="test.dies_once")
def dies_once(self, path):
    open(path, "a").write("x\\n")
    if len(open(path).readlines()) == 1:
        os.kill(os.getpid(), 9)
    return "second time"

app = real.app
'''


@pytest.fixture(scope="module")
def engine():
    if make_url(URL).host not in ("localhost", "127.0.0.1"):
        pytest.exit("TEST_DATABASE_URL must be a local database: these tests delete its tables.")
    engine = create_engine(make_url(URL).set(drivername="postgresql+psycopg2"))
    with engine.begin() as connection:
        connection.execute(text("drop table if exists dead_letter_tasks"))
    yield engine
    engine.dispose()


@pytest.fixture(scope="module")
def redis_url(tmp_path_factory):
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    server = subprocess.Popen(["redis-server", "--port", str(port), "--save", "", "--dir", str(tmp_path_factory.mktemp("redis"))],
                              stdout=subprocess.DEVNULL)
    yield f"redis://127.0.0.1:{port}/0"
    server.terminate()
    server.wait()


@pytest.fixture(scope="module")
def worker(redis_url, tmp_path_factory, engine):
    folder = tmp_path_factory.mktemp("worker")
    (folder / "worker_for_tests.py").write_text(EXTRA)
    env = {**os.environ, "REDIS_URL": redis_url, "DATABASE_URL": URL, "PYTHONPATH": f"{folder}:{ROOT}"}
    log = open(folder / "log.txt", "w+")
    process = subprocess.Popen([sys.executable, "-m", "celery", "-A", "worker_for_tests", "worker", "--loglevel=info", "--concurrency=2"],
                               cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
    wait_for(lambda: " ready" in Path(log.name).read_text(), 40)
    yield Path(log.name)
    process.send_signal(signal.SIGTERM)
    process.wait(timeout=30)


@pytest.fixture
def send(redis_url):
    from celery import Celery

    app = Celery(broker=redis_url, backend=redis_url)
    return lambda name, *args: app.send_task(name, args=[str(arg) for arg in args], task_id=str(uuid.uuid4()))


def wait_for(condition, seconds=20):
    limit = time.time() + seconds
    while not condition():
        assert time.time() < limit, "it never happened"
        time.sleep(0.1)


def dead_letters(engine, task_id):
    with engine.connect() as connection:
        return [dict(row) for row in connection.execute(
            text("select * from dead_letter_tasks where task_id = :id"), {"id": task_id}).mappings()]


def test_a_task_is_done_once_and_logged(worker, send, tmp_path):
    result = send("test.ok", tmp_path / "ran")
    assert result.get(timeout=20) == {"done": True}
    assert (tmp_path / "ran").read_text() == "x\n"
    wait_for(lambda: f"task_id={result.id} attempt=1/4 status=success duration=" in worker.read_text())


def test_retries_wait_longer_each_time_and_can_recover(worker, send, tmp_path, engine):
    result = send("test.fails", tmp_path / "ran", 2)
    assert result.get(timeout=30) == "recovered"
    first, second, third = (float(line) for line in (tmp_path / "ran").read_text().split())
    assert second - first >= 0.9 and third - second >= 1.9  # 1 and 2 seconds in these tests, 10 and 20 in real life
    assert "attempt=1/4 status=retry" in worker.read_text()
    assert dead_letters(engine, result.id) == []


def test_after_the_last_retry_it_goes_to_the_dead_letter_queue(worker, send, tmp_path, engine):
    result = send("test.fails", tmp_path / "ran", 99)
    with pytest.raises(Exception, match="provider down"):
        result.get(timeout=40)
    assert len((tmp_path / "ran").read_text().split()) == 4  # the first attempt and max_retries=3
    [letter] = dead_letters(engine, result.id)
    assert (letter["task_name"], letter["attempt"], letter["args"][1]) == ("test.fails", 4, "99")
    assert letter["error"] == "RuntimeError: provider down postgresql://***@host"
    assert f"task_id={result.id} attempt=4/4 status=failure" in worker.read_text()


def test_a_worker_that_dies_does_not_lose_the_message(worker, send, tmp_path):
    assert send("test.dies_once", tmp_path / "ran").get(timeout=40) == "second time"


def test_dead_letters_wait_in_redis_while_the_database_is_down(redis_url, engine):
    import redis
    from services import dead_letters as queue

    def broken():
        raise RuntimeError("the database is down")

    client, task_id = redis.Redis.from_url(redis_url), str(uuid.uuid4())
    queue.record(broken, client, task_id=task_id, task_name="test.x", args=["1"], attempt=4, error="boom")
    assert json.loads(client.lindex(queue.WAITING, 0))["task_id"] == task_id
    assert queue.save_waiting(lambda: engine, client) == 1
    assert (len(dead_letters(engine, task_id)), client.llen(queue.WAITING)) == (1, 0)
    assert queue.latest(engine, 1)[0]["task_id"] is not None


def test_the_real_task_is_registered_with_its_limits():
    from services.celery_app import app
    from services.tasks import run_weekly_performance

    assert run_weekly_performance.name == "pipeline.run_weekly_performance"
    assert run_weekly_performance.max_retries == 3
    assert (app.conf.task_acks_late, app.conf.task_reject_on_worker_lost, app.conf.task_time_limit) == (True, True, 660)
