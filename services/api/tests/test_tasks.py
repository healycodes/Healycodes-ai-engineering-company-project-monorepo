"""The API's side of the queue: starting a task and asking for its status. Redis is a small fake."""

import uuid

import pytest
import redis

import task_queue
from conftest import register_and_login


class FakeRedis:
    def __init__(self):
        self.keys = {}

    def set(self, key, value, ex):
        self.keys[key] = (value, ex)

    def exists(self, key):
        return key in self.keys


@pytest.fixture
def queue(monkeypatch):
    """What was sent, and the state that each task would have in Celery."""
    fake, sent, states = FakeRedis(), [], {}
    monkeypatch.setattr(task_queue, "_client", lambda: fake)
    monkeypatch.setattr(task_queue.app, "send_task", lambda name, **options: sent.append((name, options)))
    monkeypatch.setattr(task_queue.AsyncResult, "_get_task_meta",
                        lambda self: states.get(self.id, {"status": "PENDING", "result": None}))
    return sent, states


@pytest.fixture
def headers(client):
    return register_and_login(client)


@pytest.mark.parametrize("celery, status", [
    ("PENDING", "pending"), ("RECEIVED", "pending"), ("RETRY", "pending"), ("STARTED", "started"),
])
def test_status_while_it_is_not_finished(client, headers, queue, celery, status):
    task_id = task_queue.enqueue("a.task", "42")
    queue[1][task_id] = {"status": celery, "result": RuntimeError("a retry has an error too")}
    assert client.get(f"/tasks/{task_id}", headers=headers).json() == {
        "task_id": task_id, "status": status, "result": None, "error": None}


def test_result_of_a_success(client, headers, queue):
    task_id = task_queue.enqueue("a.task", "42")
    queue[1][task_id] = {"status": "SUCCESS", "result": {"rows": 3}}
    assert client.get(f"/tasks/{task_id}", headers=headers).json() == {
        "task_id": task_id, "status": "success", "result": {"rows": 3}, "error": None}


def test_a_failure_says_what_kind_but_not_the_details(client, headers, queue):
    task_id = task_queue.enqueue("a.task", "42")
    queue[1][task_id] = {"status": "FAILURE", "result": ValueError("server db.internal")}
    res = client.get(f"/tasks/{task_id}", headers=headers)
    assert (res.json()["status"], res.json()["error"]) == ("failure", "ValueError")
    assert "internal" not in res.text


def test_the_message_has_only_ids(queue):
    task_id = task_queue.enqueue("a.task", "42")
    assert queue[0] == [("a.task", {"args": ("42",), "task_id": task_id, "retry": False})]


def test_an_unknown_task_is_404_and_not_pending(client, headers, queue):
    assert client.get(f"/tasks/{uuid.uuid4()}", headers=headers).status_code == 404
    assert client.get("/tasks/not-an-id", headers=headers).status_code == 422


def test_it_needs_a_login(client, queue):
    assert client.get(f"/tasks/{uuid.uuid4()}").status_code == 401


def test_redis_down_is_503(client, headers, monkeypatch):
    def down():
        raise redis.ConnectionError("no answer")

    monkeypatch.setattr(task_queue, "_client", down)
    with pytest.raises(task_queue.QueueUnavailable):
        task_queue.enqueue("a.task", "42")
    assert client.get(f"/tasks/{uuid.uuid4()}", headers=headers).status_code == 503
