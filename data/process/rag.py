"""Knowledge base, part 1: prepare the documents and store them in Qdrant.

    docs/company-knowledge-base/*.md -> split() -> embed() -> Qdrant, collection nexova_knowledge

Searching and answering are in data/pipelines/rag.py. The design is in docs/rag/rag-design.md.

Load the documents again after changing them. From the repository root:

    uv run --project services/api python data/process/rag.py
"""

from __future__ import annotations

import base64
import os
import re
import uuid
from functools import lru_cache
from pathlib import Path

import numpy as np
from dotenv import load_dotenv
from openai import OpenAI
from qdrant_client import QdrantClient, models

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / "services" / "api" / ".env")

DOCUMENTS = ROOT / "docs" / "company-knowledge-base"
COMPANY = "nexova"
LANGUAGE = "en"
COLLECTION = "nexova_knowledge"  # fixed by the BRIEFING

# Never the model that writes the answers (GENERATION_MODEL, in data/pipelines/rag.py).
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL") or "downtown-miami/openrouter/perplexity/pplx-embed-v1-0.6b"


class NotConfigured(Exception):
    """A setting is missing in .env."""


@lru_cache
def get_ai() -> OpenAI:
    """The 4Geeks AI gateway. It has both models, and speaks the same language as OpenAI."""
    key = os.getenv("LLM_API_KEY")
    if not key:
        raise NotConfigured("LLM_API_KEY is missing. Copy the key from your 4Geeks profile to .env")
    # Short waits: the backoffice stops waiting for the API after 30 seconds.
    return OpenAI(api_key=key, base_url=os.getenv("LLM_BASE_URL") or "https://llm.4geeks.ai", timeout=12, max_retries=1)


@lru_cache
def get_qdrant() -> QdrantClient:
    return QdrantClient(url=os.getenv("QDRANT_URL") or "http://localhost:6333",
                        api_key=os.getenv("QDRANT_API_KEY") or None, timeout=10)


# --- Split ----------------------------------------------------------------

def _section(block: str, title: str) -> str:
    """The subtitle of a block: a quoted objection, a numbered name or a line that ends in a colon."""
    text = " ".join(block.split())
    if found := re.match(r'"([^"]+)"', text):
        return found[1]
    if found := re.search(r"(?:^|\s)\d+\.\s+([^:.]+):", text):
        return found[1]
    if found := re.match(r"([^:.]+):\s*-\s", text):
        return found[1]
    return title


def split(markdown: str) -> list[dict]:
    """Divide a document into complete ideas: a price block, a service, an objection with its answer.

    The documents separate ideas with an empty line. Three details keep an idea in one piece:
    - A paragraph that starts with "These" explains the one before, and stays with it.
    - "Delivery times by search type:" stays with the list that it introduces.
    - Each item of a numbered list is its own idea. What is said around the list is another one.
    """
    title_line, _, body = markdown.strip().partition("\n")
    title = title_line.lstrip("# ").strip()
    blocks: list[str] = []
    introduction = ""
    for block in (part.strip() for part in re.split(r"\n\s*\n", body) if part.strip()):
        if block.startswith("These ") and blocks:
            blocks[-1] += f"\n\n{block}"
        elif block.endswith(":"):
            introduction = f"{block}\n\n"
        elif re.match(r"\d+\.\s", block):
            blocks.append(block)
        else:
            blocks.append(introduction + block)
            introduction = ""
    if introduction:  # nothing after the list
        blocks.append(introduction.strip())
    return [{"section": _section(block, title), "text": block} for block in blocks]


def read_documents() -> list[dict]:
    """Every chunk of every document, with the fields of the BRIEFING."""
    chunks = []
    for path in sorted(DOCUMENTS.glob(f"{COMPANY}-*.{LANGUAGE}.md")):
        source = path.name.removeprefix(f"{COMPANY}-").removesuffix(f".{LANGUAGE}.md")
        for index, chunk in enumerate(split(path.read_text(encoding="utf-8"))):
            chunks.append({"company": COMPANY, "source_document": source, "section": chunk["section"],
                           "language": LANGUAGE, "chunk_index": index, "text": chunk["text"]})
    if not chunks:
        raise FileNotFoundError(f"There are no documents in {DOCUMENTS}")
    return chunks


# --- Embed and store --------------------------------------------------------

def embed(text: str) -> list[float]:
    """The vector of a text. The same function is used for the documents and for the questions."""
    clean = " ".join(text.split())
    answer = get_ai().embeddings.create(model=EMBEDDING_MODEL, input=clean, encoding_format="float")
    vector = answer.data[0].embedding
    if isinstance(vector, str):  # this model can answer with its numbers packed as bytes
        vector = np.frombuffer(base64.b64decode(vector), dtype=np.int8).tolist()
    return [float(number) for number in vector]


def _point_id(chunk: dict) -> str:
    """Always the same id for the same chunk, so loading twice replaces it instead of repeating it."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"{COMPANY}/{chunk['source_document']}/{chunk['chunk_index']}"))


def setup() -> int:
    """Load the documents in Qdrant and return how many chunks there are. Safe to run many times."""
    chunks = read_documents()
    # First all the vectors: if the AI service fails here, the collection stays as it was.
    points = [models.PointStruct(id=_point_id(chunk), vector=embed(chunk["text"]), payload=chunk) for chunk in chunks]
    size = len(points[0].vector)

    qdrant = get_qdrant()
    if qdrant.collection_exists(COLLECTION):
        if qdrant.get_collection(COLLECTION).config.params.vectors.size != size:
            qdrant.delete_collection(COLLECTION)  # another model: its vectors can't be compared
    if not qdrant.collection_exists(COLLECTION):
        qdrant.create_collection(COLLECTION, vectors_config=models.VectorParams(
            size=size, distance=models.Distance.COSINE))
    qdrant.upsert(COLLECTION, points, wait=True)
    # Chunks that are no longer in the documents.
    qdrant.delete(COLLECTION, wait=True, points_selector=models.FilterSelector(filter=models.Filter(
        must_not=[models.HasIdCondition(has_id=[point.id for point in points])])))
    return qdrant.count(COLLECTION).count


if __name__ == "__main__":
    print(f"{setup()} chunks in {COLLECTION}")
