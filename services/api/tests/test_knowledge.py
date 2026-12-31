"""POST /knowledge/query. The search and the model are tested in tests/pipelines/test_rag.py."""

import pytest

from conftest import register_and_login
from routers.knowledge import rag


@pytest.fixture
def headers(client):
    return register_and_login(client)


def test_it_answers_only_with_the_text_of_the_model(client, headers, monkeypatch):
    asked = []
    monkeypatch.setattr(rag, "query", lambda question: asked.append(question) or "It starts at 6,200 USD.")
    response = client.post("/knowledge/query", json={"question": "  How much is it?  "}, headers=headers)
    assert (response.status_code, response.json()) == (200, {"answer": "It starts at 6,200 USD."})
    assert asked == ["How much is it?"]


def test_it_needs_a_session(client):
    assert client.post("/knowledge/query", json={"question": "How much is it?"}).status_code == 401


@pytest.mark.parametrize("body", [{}, {"question": ""}, {"question": "    "}, {"question": "x" * 501}])
def test_questions_that_are_not_valid(client, headers, body):
    assert client.post("/knowledge/query", json=body, headers=headers).status_code == 422


def test_when_the_ai_is_down_it_says_so_plainly(client, headers, monkeypatch):
    def fail(question):
        raise rag.Unavailable("The assistant is not available right now. Please try again in a moment.")
    monkeypatch.setattr(rag, "query", fail)
    response = client.post("/knowledge/query", json={"question": "How much is it?"}, headers=headers)
    assert response.status_code == 503
    assert response.json()["detail"].startswith("The assistant is not available right now")
