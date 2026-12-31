"""The knowledge base without Qdrant and without AI: both are small fakes.

From the repository root: uv run --project services/api python -m pytest tests/pipelines/test_rag.py
"""

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import httpx
import openai
import pytest
from qdrant_client import QdrantClient

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "data"))

from pipelines import rag  # noqa: E402
from process import rag as store  # noqa: E402

PRICE = {"company": "nexova", "source_document": "pricing-model", "section": "Corporate training", "language": "en",
         "chunk_index": 2, "text": "8-week program: starting at 6,200 USD for groups of up to 15 people."}


class FakeQdrant:
    """Answers with the scores of the test, like Qdrant does: best first, at most `limit`."""

    def __init__(self, scores):
        self.scores, self.asked = scores, None

    def query_points(self, collection, query, limit, with_payload):
        self.asked = {"collection": collection, "query": query, "limit": limit}
        points = [SimpleNamespace(score=score, payload={**PRICE, "chunk_index": number})
                  for number, score in enumerate(self.scores)]
        return SimpleNamespace(points=points[:limit])


class FakeAI:
    """Gives the prepared answers in order and keeps what it was sent."""

    def __init__(self, *answers):
        self.answers, self.calls = list(answers), []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

    def create(self, **call):
        self.calls.append({**call, "messages": list(call["messages"])})
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=self.answers.pop(0)))])


@pytest.fixture
def search(monkeypatch):
    def prepare(*scores):
        fake = FakeQdrant(scores)
        monkeypatch.setattr(rag, "get_qdrant", lambda: fake)
        monkeypatch.setattr(rag, "embed", lambda text: [float(len(text))])
        return fake
    return prepare


@pytest.fixture
def model(monkeypatch):
    def prepare(*answers):
        fake = FakeAI(*answers)
        monkeypatch.setattr(rag, "get_ai", lambda: fake)
        return fake
    return prepare


class TestRetrieve:
    def test_what_is_under_the_minimum_is_left_out(self, search):
        search(0.81, 0.5, 0.49, 0.1)
        assert [chunk["chunk_index"] for chunk in rag.retrieve("price?", min_score=0.5)] == [0, 1]

    def test_it_can_return_nothing(self, search):
        search(0.1, 0.05)
        assert rag.retrieve("the weather?", min_score=0.2) == []

    def test_never_more_than_k(self, search):
        fake = search(*[0.9] * 10)
        assert len(rag.retrieve("price?", k=3, min_score=0.2)) == 3
        assert fake.asked == {"collection": "nexova_knowledge", "query": [6.0], "limit": 3}

    def test_it_returns_the_stored_fields_and_not_qdrant_objects(self, search):
        search(0.9)
        assert rag.retrieve("price?", min_score=0.2) == [{**PRICE, "chunk_index": 0}]


class TestGenerateAnswer:
    def test_the_model_gets_the_rules_the_context_and_the_question(self, model):
        fake = model("It starts at 6,200 USD.")
        rag.generate_answer("How much is it?", [PRICE])
        call = fake.calls[0]
        assert call["model"] == rag.GENERATION_MODEL
        system, user = call["messages"]
        assert "sales team" in system["content"] and "Never offer or suggest a discount" in system["content"]
        assert PRICE["text"] in user["content"] and "How much is it?" in user["content"]
        assert "How much is it?" not in system["content"]

    def test_without_context_the_model_is_told_so(self, model):
        fake = model("The knowledge base doesn't have enough information about that.")
        assert "enough information" in rag.generate_answer("The weather?", [])
        assert rag.NO_CONTEXT in fake.calls[0]["messages"][1]["content"]

    def test_an_invented_figure_gets_a_second_chance(self, model):
        fake = model("It starts at 5,900 USD.", "It starts at 6,200 USD.")
        assert rag.generate_answer("How much is it?", [PRICE]) == "It starts at 6,200 USD."
        assert len(fake.calls) == 2

    def test_an_invented_figure_never_reaches_the_person(self, model):
        model("It starts at 5,900 USD.", "It starts at 5,900 USD.")
        with pytest.raises(rag.Unavailable, match="reliable"):
            rag.generate_answer("How much is it?", [PRICE])

    @pytest.mark.parametrize("answer", ["It starts at 6200 USD.", "Empieza en 6.200 USD.", "1. It takes 8 weeks.", "We can't confirm 7,000 USD."])
    def test_figures_that_are_right(self, model, answer):
        model(answer)
        assert rag.generate_answer("Is it 7,000 USD?", [PRICE]) == answer


class TestQuery:
    def test_it_returns_what_the_model_writes_and_not_the_document(self, monkeypatch):
        asked = {}
        monkeypatch.setattr(rag, "retrieve", lambda question, *, min_score: asked.update(q=question, min=min_score) or [PRICE])
        monkeypatch.setattr(rag, "generate_answer", lambda question, context: f"{len(context)} source, for: {question}")
        assert rag.query("How much?") == "1 source, for: How much?"
        assert asked == {"q": "How much?", "min": rag.MIN_SCORE}

    def test_the_model_also_answers_when_nothing_was_found(self, monkeypatch, model):
        monkeypatch.setattr(rag, "retrieve", lambda question, *, min_score: [])
        fake = model("The knowledge base doesn't have enough information about that.")
        assert "enough information" in rag.query("The weather?")
        assert len(fake.calls) == 1

    @pytest.mark.parametrize("error", [
        openai.APIConnectionError(request=httpx.Request("POST", "http://ai")), store.NotConfigured("no key")])
    def test_a_service_that_is_down(self, monkeypatch, error):
        def fail(question, *, min_score):
            raise error
        monkeypatch.setattr(rag, "retrieve", fail)
        with pytest.raises(rag.Unavailable, match="not available right now"):
            rag.query("How much?")


class TestDocuments:
    def test_every_document_has_at_least_three_chunks_with_all_the_fields(self):
        chunks = store.read_documents()
        documents = {chunk["source_document"] for chunk in chunks}
        assert documents == {"service-lines", "pricing-model", "hiring-process-sla", "objection-handling"}
        for document in documents:
            own = [chunk for chunk in chunks if chunk["source_document"] == document]
            assert len(own) >= 3
            assert [chunk["chunk_index"] for chunk in own] == list(range(len(own)))
        assert all(chunk["company"] == "nexova" and chunk["language"] == "en" and chunk["section"] for chunk in chunks)

    def test_no_sentence_is_lost_or_repeated(self):
        for path in store.DOCUMENTS.glob("*.en.md"):
            text = path.read_text(encoding="utf-8")
            words = text.split("\n", 1)[1].split()
            assert sorted(words) == sorted(" ".join(chunk["text"] for chunk in store.split(text)).split())

    def test_a_condition_stays_with_its_rule(self):
        texts = [chunk["text"] for chunk in store.read_documents()]
        assert any("8 weeks average" in text and "not a\nstrict contractual guarantee" in text for text in texts)
        assert any("22% seems expensive" in text and "Ibáñez's approval" in text for text in texts)

    def test_every_expected_chunk_of_the_evaluation_exists(self):
        cases = json.loads((ROOT / "data" / "eval" / "test-queries.json").read_text(encoding="utf-8"))["queries"]
        chunks = store.read_documents()
        for case in cases:
            matches = [c for c in chunks if all(c[field] == value for field, value in case["expected"].items())]
            assert len(matches) == 1, case["question"]
        assert len(cases) >= 8
        assert {case["expected"]["source_document"] for case in cases} == {chunk["source_document"] for chunk in chunks}


class TestSetup:
    """With a real Qdrant collection, in memory."""

    @pytest.fixture
    def qdrant(self, monkeypatch):
        client = QdrantClient(":memory:")
        monkeypatch.setattr(store, "get_qdrant", lambda: client)
        monkeypatch.setattr(store, "embed", lambda text: [float(len(text)), 1.0, 0.0])
        return client

    def test_running_it_twice_does_not_repeat_anything(self, qdrant):
        first = store.setup()
        assert store.setup() == first == len(store.read_documents())
        saved = {json.dumps(p.payload, sort_keys=True) for p in qdrant.scroll("nexova_knowledge", limit=100)[0]}
        assert saved == {json.dumps(chunk, sort_keys=True) for chunk in store.read_documents()}

    def test_what_is_no_longer_in_the_documents_goes_away(self, qdrant, monkeypatch):
        store.setup()
        monkeypatch.setattr(store, "read_documents", lambda: [PRICE])
        assert store.setup() == 1

    def test_another_embedding_model_starts_a_new_collection(self, qdrant, monkeypatch):
        store.setup()
        monkeypatch.setattr(store, "embed", lambda text: [1.0, 2.0])
        assert store.setup() == len(store.read_documents())
        assert qdrant.get_collection("nexova_knowledge").config.params.vectors.size == 2

    def test_if_the_ai_fails_the_collection_stays(self, qdrant, monkeypatch):
        total = store.setup()

        def fail(text):
            raise RuntimeError("AI is down")
        monkeypatch.setattr(store, "embed", fail)
        with pytest.raises(RuntimeError):
            store.setup()
        assert qdrant.count("nexova_knowledge").count == total


def test_the_two_models_are_different():
    assert store.EMBEDDING_MODEL != rag.GENERATION_MODEL


@pytest.mark.parametrize("sent", [[1, -2, 3], "Af4D"])  # numbers, or the same ones packed as bytes
def test_embed_understands_both_formats(monkeypatch, sent):
    call = {}
    reply = SimpleNamespace(data=[SimpleNamespace(embedding=sent)])
    fake = SimpleNamespace(embeddings=SimpleNamespace(create=lambda **options: call.update(options) or reply))
    monkeypatch.setattr(store, "get_ai", lambda: fake)
    assert store.embed("two\n  lines") == [1.0, -2.0, 3.0]
    assert call["input"] == "two lines" and call["model"] == store.EMBEDDING_MODEL
