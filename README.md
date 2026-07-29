# Clinical Evidence Research Assistant

A multi-agent system (LangGraph + OpenAI) that answers clinical research questions with citation-grounded evidence summaries. A supervisor agent routes work between a planner, retriever, analyst, critic, and synthesizer — every run is checkpointed, resumable, and streamed live to the UI.

> ⚠️ **Disclaimer:** This is a research and portfolio tool. It is **not** medical advice and must not be used for clinical decision-making.

**Example query:** *"What's the current evidence for GLP-1 agonists in non-diabetic patients with NAFLD?"*
**Output:** a synthesized summary where every claim carries an inline citation to a PubMed abstract or guideline chunk, plus an evidence-quality note (study types, sample sizes, recency).

---

## Architecture

```
                    ┌─────────────┐
      user ──SSE──▶ │  FastAPI    │
                    └──────┬──────┘
                           ▼
                    ┌─────────────┐
              ┌────▶│ Supervisor  │◀────┐
              │     └──────┬──────┘     │
              │  routes via structured  │
              │  output + iteration cap │
        ┌─────┴───┬────────┬───────┬────┴────┐
        ▼         ▼        ▼       ▼         ▼
     Planner  Retriever  Analyst  Critic  Synthesizer
                  │                  │
        ┌─────────┴───────┐    rejects draft w/
        ▼                 ▼    structured feedback
   PubMed E-utils    pgvector       (≤2 loops)
   (live API)        (guideline corpus)

   State: Pydantic models + LangGraph Postgres checkpointer
```

### Agent roster

| Agent | Responsibility | Failure behavior |
|---|---|---|
| **Supervisor** | Chooses the next node via structured output (enum of actions); enforces `MAX_ITERATIONS`; owns the terminal "cannot answer, here's why" path | Terminates gracefully with an explanation, never loops forever |
| **Planner** | Decomposes the question into PICO-framed sub-queries (Population, Intervention, Comparator, Outcome); flags ambiguous questions | Ambiguity triggers a LangGraph `interrupt()` — the graph pauses and asks the user to clarify, then resumes from checkpoint |
| **Retriever** | Hybrid retrieval: live PubMed E-utilities (esearch → efetch) + pgvector similarity search over the guideline corpus; dedupes and ranks | Falls back to local corpus only if PubMed is unreachable; records the degradation in state |
| **Analyst** | Extracts effect sizes / sample sizes / stats from abstracts; runs pandas summaries in a restricted sandbox (no network, 10s timeout) | Sandbox errors are captured in state, never crash the run |
| **Critic** | Extracts atomic claims from the draft, matches each to a retrieved chunk, returns structured accept/reject with per-claim feedback; **revision loop capped at 2** | After 2 rejections, the synthesizer must drop unsupported claims rather than retry |
| **Synthesizer** | Final answer with inline citations `[1]`, `[2]` and an evidence-quality note | Unsupported claims are omitted, never softened into weasel wording |

---

## API contract (frozen — the eval harness depends on it)

`POST /query` — SSE stream of graph events, terminating in a `result` event:

```jsonc
// event: agent_step (many, streamed live)
{ "node": "retriever", "summary": "Fetched 14 abstracts for sub-query 2/3",
  "iteration": 3, "tokens": {"in": 1840, "out": 260}, "latency_ms": 2100 }

// event: result (final)
{
  "run_id": "uuid",
  "question": "...",
  "answer": "…markdown with inline [1] citations…",
  "citations": [ {"id": 1, "source": "pubmed", "pmid": "38member...", "title": "...", "url": "..."} ],
  "retrieved_chunks": [ {"chunk_id": "...", "source": "...", "score": 0.83, "text": "..."} ],
  "sub_queries": ["...", "..."],
  "critic": {"revisions": 1, "rejected_claims": ["..."]},
  "agent_trace": [ /* ordered agent_step objects */ ],
  "usage": {"total_tokens": 41230, "cost_usd": 0.084, "wall_time_s": 38.2},
  "status": "complete" | "clarification_needed" | "failed_gracefully"
}
```

Also: `GET /runs/{run_id}` (replay a checkpointed run), `POST /runs/{run_id}/resume` (answer a clarification interrupt), `GET /health`.

**The `retrieved_chunks`, `citations`, `agent_trace`, and `usage` fields are required in every result** — the companion eval repo (`clinical-evidence-evals`) consumes them.

---

## Tech stack

- Python 3.12, LangGraph (StateGraph + Postgres checkpointer; SQLite checkpointer in dev/tests)
- OpenAI API — model per role assigned in `config/models.yaml` (never hardcoded); strong model for supervisor/planner/critic, cheap model for retrieval query generation
- Postgres + pgvector (one database: checkpoints + vectors)
- FastAPI + SSE; minimal single-page UI (vanilla JS or React) rendering the live agent trace
- Docker Compose (`app` + `postgres`); deployable to Fly.io / Railway / Cloud Run

## Data sources (all free)

| Source | Use |
|---|---|
| PubMed E-utilities (`esearch` + `efetch`, XML) | Live literature retrieval; NCBI API key via env lifts rate limit to 10 req/s |
| Guideline corpus (USPSTF / WHO / AHRQ PDFs & HTML, metabolic-cardiovascular domain, ~50–150 docs) | Chunked + embedded into pgvector by `ingestion/` scripts |
| ClinicalTrials.gov API v2 *(optional, milestone M6)* | "What's in the pipeline" sub-queries |

## Repo structure

```
clinical-evidence-agent/
├── agent/
│   ├── graph.py            # StateGraph wiring, checkpointer selection
│   ├── state.py            # Pydantic state models
│   ├── nodes/              # supervisor.py, planner.py, retriever.py,
│   │                       # analyst.py, critic.py, synthesizer.py
│   ├── tools/              # pubmed.py, vectorstore.py, sandbox.py
│   └── api.py              # FastAPI + SSE
├── config/models.yaml      # model-per-role + temperature + max_tokens
├── ingestion/              # fetch_guidelines.py, chunk_and_embed.py
├── ui/                     # static single-page trace viewer
├── tests/                  # unit + graph integration tests (mocked LLM)
├── docker-compose.yml
└── .env.example            # OPENAI_API_KEY, NCBI_API_KEY, DATABASE_URL
```

## Quickstart

```bash
cp .env.example .env        # add your keys
docker compose up -d postgres
python -m ingestion.fetch_guidelines && python -m ingestion.chunk_and_embed
uvicorn agent.api:app --reload
# open http://localhost:8000  → seeded example query available in the UI
```

## Milestones & acceptance criteria

| # | Milestone | Done when |
|---|---|---|
| M0 | Scaffold | Repo structure, compose file, lint/test tooling, CI running an empty test suite |
| M1 | Data foundation | CLI returns ranked pgvector chunks + live PubMed abstracts for a query; ingestion idempotent |
| M2 | Baseline RAG | Two-node graph (retrieve → synthesize) with checkpointer; answers carry inline citations; `GET /runs/{id}` replays a run |
| M3 | Supervisor + planner | Multi-step routing with iteration cap; PICO decomposition; graceful terminal failure path demonstrated in a test |
| M4 | Analyst + critic | Critic catches a planted hallucination in an integration test and forces a revision; sandbox blocks network + times out |
| M5 | Serving + HITL + deploy | SSE trace streams in UI; `interrupt()` clarification round-trips; Dockerized; deployed with public URL |
| M6 | Stretch | ClinicalTrials.gov source; parallel `Send` fan-out for sub-queries |
