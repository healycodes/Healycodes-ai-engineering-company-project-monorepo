# Support agent

The assistant that answers questions from Nexova's documents, the support tickets and the stock, as a [LangGraph](https://docs.langchain.com/oss/python/langgraph/overview) graph. It decides by itself where to look. Every step can be seen, tested and repeated on its own.

## The graph

```mermaid
flowchart TD
  S([Question]) --> R[receive_question]
  R -->|empty| X[reject_question]
  R -->|has text| C[choose_sources]
  C --> P{Next source<br/>in the plan?}
  P -->|tickets| T[look_up_tickets]
  P -->|stock| K[look_up_stock]
  P -->|documents| D[retrieve]
  T --> P
  K --> P
  D --> P
  P -->|done, something found| G[generate_answer]
  P -->|done, a tool had no answer| Q[explain_problem]
  P -->|done, nothing found| N[no_information]
  X --> E([End])
  G --> E
  Q --> E
  N --> E
```

| Step | What it does |
| --- | --- |
| `receive_question` | Cleans the spaces of the question |
| `reject_question` | Asks for a question. Nothing is searched |
| `choose_sources` | A model decides where to look: documents, tickets, stock, or more than one |
| `look_up_tickets` | Reads the incident manager, through the MCP server |
| `look_up_stock` | Reads the inventory, through the MCP server |
| `retrieve` | Calls `retrieve()` of [`data/pipelines/rag.py`](../../data/pipelines/rag.py) |
| `generate_answer` | Calls `generate_answer()` with everything found. It doesn't search again |
| `explain_problem` | Says what a tool couldn't confirm. No model |
| `no_information` | Says that the documents don't have it. No model, so nothing can be invented |

The diamond is not a step. It is the decision `next_step()`, after each source.

**State:** `question`, `plan`, `pending` (sources still to do), `context`, `problems` (what a tool couldn't confirm), `answer` and `outcome`. There is no conversation history, because each question is answered alone.

**Built when the API starts.** `build_graph()` compiles the graph, and a mistake stops the API there. LangGraph finds a missing node or a missing start. It doesn't notice three other mistakes, so the code checks them: a node that nobody goes to, a path with no end, and a result with a misspelled name.

## Use it

| Endpoint (all need a login) | What it does |
| --- | --- |
| `POST /agent/query` | `{"question"}` answers `{"answer", "outcome", "sources", "run_id"}` |
| `GET /agent/runs/{run_id}` | The trace of one of your runs. Managers and admins can see everyone's |
| `GET /agent/runs` | The latest runs. Managers and admins only |

The **Sales assistant** page of the backoffice uses `POST /agent/query`. `POST /knowledge/query` still works.

It needs the same as the knowledge base: `LLM_API_KEY`, and Qdrant with the documents loaded ([how](../rag/rag-design.md#run-it)). Tickets and stock need the MCP server and its login provider: `docker compose up` starts them, after `python3 mcps/company-tools/prepare.py`. The stock also needs `DATABASE_URL`. Without them, the agent says that it couldn't confirm it, and the rest works.

## The tools

Policies and prices change little, so they are in the documents. A ticket can change in a minute, so it is read when someone asks.

| | Tickets | Stock |
| --- | --- | --- |
| MCP tool | `get_incident`, `list_incidents` | `query_inventory` |
| Asks with | `ticket_id`, or `status`, `category`, `source` and `branch` | `product`, and `office` if the person said it |
| Gets | Number, status, category, source, branch and dates | Name, SKU, office, stock and minimum |
| Time limit | 3 seconds | 4 seconds |

- **There is one way to the data:** the MCP server [`mcps/company-tools`](../../mcps/company-tools/README.md), with `langchain-mcp-adapters`. The agent doesn't read the services of the API any more, and a test checks it.
- **They only read.** Asked to change a ticket, the agent says that it can't. It has its own account in the login provider, without permission to write, so the server would refuse too.
- **The title and the description of a ticket never arrive.** The server doesn't send them: they can have personal data, and the answer is written by an external AI service.
- **If a tool fails, takes too long or finds nothing,** the person reads "I couldn't confirm the status of ticket 482 right now", or that the ticket doesn't exist. The model never sees it, so it can't make up a status. If the question also needed the documents, that part is still answered.

**What the code checks in the plan of the model**

- A ticket number that is not in the question is rejected. It would be somebody else's ticket.
- `NXV-000482` is a number of the old system, and not ticket 482. The agent finds the right one.
- An office that the person didn't say is ignored. It would hide the stock of the other one.
- If the plan can't be understood twice, the agent uses the documents. The worst that can happen there is "I don't have information".

## Traces and checkpoints

Every run is saved in `services/api/data/agent.sqlite` (`AGENT_DB_PATH`), also when it fails.

- **Trace:** the steps in order, how long each one took and what it produced. Documents are named and not copied. If a step fails, the trace says which one.
- **Checkpoints:** the state after each step. If the model fails, `Agent.resume(run_id)` continues from there without searching again, even after a restart.

Two real traces. In the first one the agent used the ticket tool:

| Step | Time | What it produced |
| --- | --- | --- |
| `receive_question` | 3 ms | "What's the status of ticket 12?" |
| `choose_sources` | 9,042 ms | `{"ticket": {"ticket_id": "12"}}` |
| `look_up_tickets` | 2 ms | Ticket 12. Status: resolved. Category: process error. Source: customer. Branch: central. Opened on 5 January 2024. Last change on 5 January 2024. |
| `generate_answer` | 9,777 ms | "The status of ticket 12 is resolved." |

In the second one, the documents:

| Step | Time | What it produced |
| --- | --- | --- |
| `receive_question` | 7 ms | "How much does an 8-week training program cost?" |
| `choose_sources` | 7,958 ms | `{"documents": true}` |
| `retrieve` | 1,545 ms | `pricing-model#2 Corporate training`, and 3 more |
| `generate_answer` | 30,019 ms | "The 8-week program starts at 6,200 USD for groups of up to 15 people." |

The steps with a model are slow because it was a small one on a computer without a graphics card.

Questions can have a client's data, so runs are deleted after 30 days, and the question never goes to the logs. LangSmith is not used: nothing leaves the server.

## Evals

```bash
uv run --project services/api python -m pytest tests/pipelines/test_agent_evals.py -v
```

They read real traces from [`agent-traces.json`](../../data/eval/agent-traces.json), so they are free, fast and always the same. They check:

- **Where it looks:** ticket questions use the tool and not the documents, and policy questions the opposite. A question about both uses both.
- **Live data:** the status, the number of tickets and the stock are the ones that the tool read.
- **The path:** it searches before it writes. With nothing found, it doesn't use the model. An empty question isn't searched.
- **The answer:** the price is the one in the documents, a discount needs Marcos Ibáñez, the replacement keeps its condition, and every figure is in the documents.

After changing the graph, the instructions, the documents or a model, record the traces again. An eval fails if they are from another graph.

```bash
uv run --project services/api python scripts/record_agent_traces.py
```

The file says which models were used. For now they are local test models: a compact copy of the 4Geeks embedding model, and Qwen3 4B in place of `gpt-6-luna`.
