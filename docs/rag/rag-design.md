# Knowledge base: how it works

Marcos Ibáñez's sales team asks a question, and gets an answer written from Nexova's own documents. The answer is always written by a model. What the search finds is never shown as it is.

![Sales assistant](./sales-assistant.png)

## From a document to an answer

```mermaid
flowchart LR
  subgraph Load["Load the documents: data/process/rag.py"]
    D[4 documents] --> S["split()"] --> E1["embed()"] --> Q[(Qdrant<br/>nexova_knowledge)]
  end
  subgraph Ask["Answer a question: data/pipelines/rag.py"]
    P[Question] --> E2["embed()"] --> R["retrieve()"] --> G["generate_answer()"] --> A[Answer]
  end
  Q --> R
```

| Step | Function | What it does |
| --- | --- | --- |
| 1 | `setup()` | Reads `docs/company-knowledge-base/`, splits it and saves 14 chunks in Qdrant |
| 2 | `embed()` | Turns a text into a vector. The same function for documents and questions |
| 3 | `retrieve()` | Finds the 5 closest chunks and drops the ones under the minimum score |
| 4 | `generate_answer()` | Puts the rules, the chunks and the question together, and the model writes |
| 5 | `query()` | `retrieve()` + `generate_answer()`. The only one that the API uses |

`POST /knowledge/query` receives `{"question"}` and answers `{"answer"}`. The page is `/knowledge` in the backoffice, "Sales assistant". Both need a login.

## Run it

You need a key: 4Geeks profile > **Resources** > **LLM API Keys**. Put it in `services/api/.env` as `LLM_API_KEY` (with Docker, in the root `.env`).

```bash
docker compose up -d qdrant
uv run --project services/api python data/process/rag.py              # load the documents: "14 chunks in nexova_knowledge"
uv run --project services/api python scripts/evaluate_retrieval.py    # measure the search
uv run --project services/api python -m pytest tests/pipelines/test_rag.py
```

With everything in Docker, load the documents with `docker compose exec api python /repo/data/process/rag.py`. Load them again after changing a document or the embedding model.

## How the documents are split

**One chunk is one complete idea**, not a number of characters. The four documents already separate ideas with an empty line, so that is the main rule.

| Document | Chunks | One chunk is |
| --- | --- | --- |
| `service-lines` | 4 | A service, and one with what is common to the three |
| `pricing-model` | 3 | All the conditions of a service's price |
| `hiring-process-sla` | 3 | The times, the escalation rule, and the exception for restricted locations |
| `objection-handling` | 4 | An objection with its answer |

Three details keep a rule in one piece:

- **A paragraph that starts with "These" stays with the one before.** If not, "8 weeks average" would be separated from "not a strict contractual guarantee".
- **A line that ends in a colon stays with its list.**
- **Each item of a numbered list is its own chunk**, because each one is a different service.

Chunks have between 20 and 63 words. They don't overlap, because no idea is cut. A test checks that no word of the documents is lost or repeated.

**Tried and discarded:** adding the document's title and the introduction of the list to every chunk. Repeated text made the chunks look alike, and Recall@3 was 81% instead of 100%. The document and the section are saved as separate fields, and the model sees them.

**Loading twice is safe.** Each chunk has a fixed id made from its document and position, so it is replaced and not repeated. Chunks that no longer exist are deleted. All the vectors are calculated first: if the AI service fails halfway, the collection stays as it was.

## Models

| Job | Model | Why |
| --- | --- | --- |
| Embeddings | `perplexity/pplx-embed-v1-0.6b` | The embeddings model that 4Geeks gives. It understands several languages, so questions in Spanish find documents in English |
| Answers | `openai/gpt-6-luna` | One of the chat models that 4Geeks gives |

They are two different models, both from the 4Geeks gateway (`https://llm.4geeks.ai`). Their ids are in `.env`.

- **Vector:** 1,024 numbers.
- **Distance:** cosine. The model's vectors don't all have the same length, and cosine only compares their direction.
- **Preparation:** line breaks and double spaces are removed. Nothing else, because this model needs no special instructions before the text.

## Minimum score: 0.20

| Kind of question | Best scores |
| --- | --- |
| Answered in the documents (16) | 0.28 to 0.80 |
| Nothing to do with Nexova (6) | 0.03 to 0.10 |
| About Nexova, but not in the documents (2) | 0.23 and 0.54 |

0.20 leaves out what has nothing to do with us, with some distance to the lowest right answer (0.28). Losing a right chunk is worse than letting an extra one through, because the model can ignore an extra one.

**The score is not enough for the last group.** "How many employees does Nexova have?" gets 0.54, because it is about Nexova. There, the instructions tell the model to say that it doesn't have enough information.

## Results

**Recall@3: 100% (16 of 16).** The BRIEFING asks for at least 80%. In 14 questions the right chunk was the first one. The questions are in [`test-queries.json`](../../data/eval/test-queries.json) and each result in [`retrieval-results.json`](../../data/eval/retrieval-results.json).

It was measured with the published version of `pplx-embed-v1-0.6b`, the same model as in the gateway, running on a local computer. Run the evaluation again with your key to confirm it.

## Rules for the answers

The instructions follow the BRIEFING:

| Rule | How it is applied |
| --- | --- |
| The voice of a Nexova salesperson | Instructions: "we", confident, helps to move the sale forward |
| Never invent a figure | Instructions, and a check in code: a number that is not in the chunks or in the question is rejected. The model gets a second chance. If it fails again, the person sees an error and not the figure |
| No discount under 22% | Instructions: a person has to approve it |
| Times are averages | Instructions: if they ask for a guarantee of time, the answer starts with "No" |
| Open about competitors | Instructions: first, that we may have worked with them |
| Not in the documents | The model says that it doesn't have enough information |

Example, with a small local model (Qwen3 4B) in place of the gateway's:

> **Can we lower the fee from 22% to 15% for a big client?**
> We cannot lower the fee below 22% without Marcos Ibáñez's approval. The current fee structure includes a 6-month replacement guarantee and reference verification, which justifies the rate.

## Limits

- **The answers were tried with a small local model, not with `gpt-6-luna`.** The small one sometimes said "we do not have" when the documents just don't say it. Try the 8 questions in `unanswered` with the real model before giving it to the team.
- The figures check only looks at numbers. "Six months" in words is not checked, and neither is a real number used for the wrong service.
- It only has the four documents in English. The assistant doesn't remember earlier questions.
- Questions go to an external AI service, so the page asks not to write names of clients or candidates. The question is not saved in the logs.
