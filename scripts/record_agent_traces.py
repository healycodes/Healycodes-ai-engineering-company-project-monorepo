"""Ask the evaluation questions to the real agent, and save its traces for the evals.

It uses the real models, Qdrant, incident manager and inventory. It needs LLM_API_KEY, DATABASE_URL, the MCP server running,
the documents loaded (data/process/rag.py) and the tickets loaded (scripts/seed_incidents.py). The evals only read the file, so they are free, fast and always the same.
Run it again after changing the graph, the instructions, the documents or a model:

    uv run --project services/api python scripts/record_agent_traces.py
    uv run --project services/api python -m pytest tests/pipelines/test_agent_evals.py -v
"""

import json
import sys
import tempfile
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "services" / "api"), str(ROOT / "data")]

from agent.runs import Agent, RunFailed  # noqa: E402
from pipelines.rag import GENERATION_MODEL  # noqa: E402
from process.rag import EMBEDDING_MODEL  # noqa: E402

QUESTIONS = ROOT / "data" / "eval" / "agent-questions.json"
TRACES = ROOT / "data" / "eval" / "agent-traces.json"


def main() -> int:
    questions = json.loads(QUESTIONS.read_text(encoding="utf-8"))["questions"]
    with tempfile.TemporaryDirectory() as folder:
        agent = Agent(Path(folder) / "agent.sqlite")
        traces = {}
        for name, question in questions.items():
            try:
                run = agent.ask(question, user_uuid="evaluation")
            except RunFailed as failure:
                print(f"{failure}: {failure.trace.error}. Nothing was saved.")
                return 1
            traces[name] = run.model_dump(mode="json", exclude={"user_uuid", "failed_node", "error"})
            print(f"\n{name}: {question.strip() or '(empty)'}\n  {' > '.join(s.node for s in run.steps)}\n  sources: {', '.join(run.sources) or 'none'}\n  {run.answer}")
        saved = {
            "recorded": date.today().isoformat(),
            "generation_model": GENERATION_MODEL, "embedding_model": EMBEDDING_MODEL,
            # The evals compare it with the graph in the code, to notice traces that are out of date.
            "graph": agent.graph.get_graph().draw_mermaid(),
            "traces": traces,
        }
    TRACES.write_text(json.dumps(saved, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"\nSaved in {TRACES.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
