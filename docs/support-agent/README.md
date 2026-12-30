# Support agent

The assistant that answers questions from Nexova's documents, as a [LangGraph](https://docs.langchain.com/oss/python/langgraph/overview) graph. Every step can be seen, tested and repeated on its own.

## The graph

```mermaid
flowchart TD
  S([Question]) --> R[receive_question]
  R -->|empty| X[reject_question]
  R -->|has text| T[retrieve]
  T -->|something close enough| G[generate_answer]
  T -->|nothing| N[no_information]
  X --> E([End])
  G --> E
  N --> E
```

| Step | What it does |
| --- | --- |
| `receive_question` | Cleans the spaces of the question |
| `reject_question` | Asks for a question. Nothing is searched |
| `retrieve` | Calls `retrieve()` of [`data/pipelines/rag.py`](../../data/pipelines/rag.py) |
| `generate_answer` | Calls `generate_answer()` with what `retrieve` found. It doesn't search again |
| `no_information` | Says that the documents don't have it. No model, so nothing can be invented |

**State:** `question`, `context`, `answer` and `outcome`. There is no conversation history, because each question is answered alone.

**Built when the API starts.** `build_graph()` compiles the graph, and a mistake stops the API there. LangGraph finds a missing node or a missing start. It doesn't notice three other mistakes, so the code checks them: a node that nobody goes to, a path with no end, and a result with a misspelled name.

## Use it

| Endpoint (all need a login) | What it does |
| --- | --- |
| `POST /agent/query` | `{"question"}` answers `{"answer", "outcome", "run_id"}` |
| `GET /agent/runs/{run_id}` | The trace of one of your runs. Managers and admins can see everyone's |
| `GET /agent/runs` | The latest runs. Managers and admins only |

The **Sales assistant** page of the backoffice uses `POST /agent/query`. `POST /knowledge/query` still works.

It needs the same as the knowledge base: `LLM_API_KEY`, and Qdrant with the documents loaded ([how](../rag/rag-design.md#run-it)).

## Traces and checkpoints

Every run is saved in `services/api/data/agent.sqlite` (`AGENT_DB_PATH`), also when it fails.

- **Trace:** the steps in order, how long each one took and what it produced. Documents are named and not copied. If a step fails, the trace says which one.
- **Checkpoints:** the state after each step. If the model fails, `Agent.resume(run_id)` continues from there without searching again, even after a restart.

One real trace:

| Step | Time | What it produced |
| --- | --- | --- |
| `receive_question` | 7 ms | "How much does an 8-week training program cost?" |
| `retrieve` | 1,632 ms | `pricing-model#2 Corporate training`, and 3 more |
| `generate_answer` | 49,643 ms | "The 8-week program starts at 6,200 USD for groups of up to 15 people." |

The last time is long because it was a small model on a computer without a graphics card.

Questions can have a client's data, so runs are deleted after 30 days, and the question never goes to the logs. LangSmith is not used: nothing leaves the server.

## Evals

```bash
uv run --project services/api python -m pytest tests/pipelines/test_agent_evals.py -v
```

They read real traces from [`agent-traces.json`](../../data/eval/agent-traces.json), so they are free, fast and always the same. They check:

- **The path:** it searches before it writes. With nothing found, it doesn't use the model. An empty question isn't searched.
- **The answer:** the price is the one in the documents, a discount needs Marcos Ibáñez, the replacement keeps its condition, and every figure is in the documents.

After changing the graph, the instructions, the documents or a model, record the traces again. An eval fails if they are from another graph.

```bash
uv run --project services/api python scripts/record_agent_traces.py
```

The file says which models were used. For now they are local test models: a copy of the 4Geeks embedding model, and Qwen3 4B in place of `gpt-6-luna`.
