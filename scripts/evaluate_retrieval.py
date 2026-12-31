"""Measure how well the knowledge base finds the right piece of the documents.

Runs data/eval/test-queries.json and writes data/eval/retrieval-results.json with Recall@3,
the target of the BRIEFING (at least 80%), and the scores behind MIN_SCORE. Load the documents
first (data/process/rag.py). From the repository root:

    uv run --project services/api python scripts/evaluate_retrieval.py
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "data"))

from pipelines.rag import MIN_SCORE, TOP_K  # noqa: E402
from process.rag import COLLECTION, EMBEDDING_MODEL, embed, get_qdrant  # noqa: E402

QUERIES = ROOT / "data" / "eval" / "test-queries.json"
RESULTS = ROOT / "data" / "eval" / "retrieval-results.json"
TARGET = 0.8


def search(question: str) -> list:
    return get_qdrant().query_points(COLLECTION, query=embed(question), limit=TOP_K, with_payload=True).points


def rank_of(expected: dict, points: list) -> int | None:
    """Position of the expected chunk, starting at 1."""
    for position, point in enumerate(points, start=1):
        if all(point.payload[field] == value for field, value in expected.items()):
            return position
    return None


def main() -> int:
    cases = json.loads(QUERIES.read_text(encoding="utf-8"))
    rows = []
    for case in cases["queries"]:
        points = search(case["question"])
        rank = rank_of(case["expected"], points)
        rows.append({
            "question": case["question"], "rank": rank,
            "score": round(points[rank - 1].score, 3) if rank else None,
        })
    outside = [{"question": question, "best_score": round(search(question)[0].score, 3)}
               for question in cases["unanswered"]]

    recall = sum(1 for row in rows if row["rank"] and row["rank"] <= 3) / len(rows)
    # The same, after removing what is under MIN_SCORE: what retrieve() really gives to the model.
    kept = sum(1 for row in rows if row["rank"] and row["rank"] <= 3 and row["score"] >= MIN_SCORE) / len(rows)
    result = {
        "embedding_model": EMBEDDING_MODEL, "min_score": MIN_SCORE, "questions": len(rows),
        "recall_at_3": round(recall, 3), "recall_at_3_over_min_score": round(kept, 3),
        "first_place": sum(row["rank"] == 1 for row in rows),
        "queries": rows, "unanswered": outside,
    }
    RESULTS.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if kept >= TARGET else 1


if __name__ == "__main__":
    sys.exit(main())
