# CLAUDE.md — clinical-evidence-agent

Instructions for Claude Code working in this repo. The full product spec is in `README.md` — read it first. This file tells you *how* to build it.

## What this is

A multi-agent clinical evidence research assistant: LangGraph supervisor pattern, OpenAI models, PubMed + pgvector retrieval, FastAPI/SSE serving. It is a portfolio project targeting L4/L5 AI-engineering interviews — **code quality, observability, and defensible design decisions matter more than feature count.**

## Build order — work milestone by milestone

Build in the milestone order defined in README.md (M0 → M5). **Do not skip ahead.** A milestone is complete only when:

1. Its acceptance criteria in README.md pass,
2. `pytest` is green and `ruff check .` is clean,
3. The app still starts (`docker compose up` / `uvicorn agent.api:app`).

After each milestone, stop and summarize what was built, what was deferred, and any deviations from the spec — then wait for confirmation before starting the next milestone. Git-commit at the end of every confirmed milestone with message `M<n>: <summary>`.

If something cannot be completed without a human (real API keys, deployment credentials, a live external service), do NOT fake it or skip silently: implement it against recorded/synthetic fixtures so tests pass, and note exactly what the human must do in the milestone summary.

## Hard rules

- **Never hardcode model names.** Every LLM call resolves its model, temperature, and max_tokens from `config/models.yaml` keyed by agent role. If the configured model errors as unknown, fail with a clear message telling the user to update the config — do not silently substitute.
- **The API result contract in README.md is frozen.** `retrieved_chunks`, `citations`, `agent_trace`, and `usage` must be present in every result — a separate eval repo consumes them. Changing field names or shapes requires explicit user approval.
- **All routing via structured outputs.** The supervisor returns a Pydantic model with an enum of next actions — never parse free text to decide control flow.
- **Checkpointing is not optional.** Every graph invocation uses a checkpointer (Postgres in prod, SQLite in dev/tests). Any new node must keep state serializable.
- **Iteration caps everywhere.** Supervisor loop ≤ `MAX_ITERATIONS` (default 12); critic revision loop ≤ 2. Caps live in config, and hitting a cap produces `status: failed_gracefully` with an explanation — never an exception to the user.
- **The sandbox is a real sandbox.** Analyst code execution: subprocess with no network, 10s timeout, memory cap, temp-dir cwd. Never `exec()` LLM output in-process.
- **No fabricated data.** Never invent PMIDs, citations, or corpus documents. Test fixtures must be clearly labeled synthetic (`tests/fixtures/`).
- **Secrets via env only** (`.env` locally, never committed). Required: `OPENAI_API_KEY`, `DATABASE_URL`; optional: `NCBI_API_KEY`.
- **Medical disclaimer** stays visible in the UI and README.

## Code conventions

- Python 3.12, type hints everywhere, Pydantic v2 models for all state/IO boundaries.
- `ruff` for lint+format (line length 100); `pytest` + `pytest-asyncio` for tests.
- Keep nodes thin: each file in `agent/nodes/` exposes one node function plus its Pydantic input/output models. Shared logic goes in `agent/tools/`.
- Log with `structlog` (JSON in prod): every LLM call logs role, model, tokens in/out, latency; every node logs entry/exit with `run_id`.
- Docstrings explain *why* (design decisions), not *what*.

## Testing strategy

- **Never call the real OpenAI or PubMed APIs in tests.** LLM calls go through a single client wrapper (`agent/tools/llm.py`) that tests replace with recorded/synthetic fixtures. PubMed responses are recorded XML fixtures.
- Each node gets unit tests for its happy path + its failure behavior (README table, "Failure behavior" column).
- Graph-level integration tests (SQLite checkpointer): a full run on a fixture question; a resumed run after a simulated crash mid-graph; the M4 planted-hallucination test (critic must reject a draft containing a claim absent from retrieved chunks).
- Keep a small `make demo` target that runs one real end-to-end query (real APIs) for manual verification — excluded from CI.

## Commands

```bash
docker compose up -d postgres      # infra
pytest                             # tests (no external calls)
ruff check . && ruff format .      # lint/format
python -m ingestion.fetch_guidelines && python -m ingestion.chunk_and_embed
uvicorn agent.api:app --reload     # serve
make demo                          # one real end-to-end query (costs money)
```

## Design decisions already made — do not relitigate

pgvector over a dedicated vector DB (one Postgres for checkpoints + vectors); supervisor pattern over swarm/handoff (explicit routing is easier to defend and to eval); critic revision cap of 2 (cost/latency tradeoff); PICO framing for decomposition (domain-standard); SSE over WebSockets (one-directional streaming is all we need). If you believe one of these is wrong, say so and ask — don't silently change it.
