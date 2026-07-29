# NOTES.md — my design-decision notebook (clinical-evidence-agent)

How to use this file: before each milestone, answer the sketch questions in your own
words (bullet points are fine). After Claude Code builds the milestone, come back and
fill in "What the build did differently" and "Explain-out-loud answers." Commit this
file with every milestone — by the end, it's your interview prep document.

---

## M0 — Scaffold  ✅ (Q&A pre-filled; rewrite answers in your own words as you verify)

**Q1. What folders does this project need, and what belongs in each?**
A: `agent/` (runtime: graph, nodes, tools, API), `ingestion/` (data-loading scripts —
separate because they run on a different cadence than the server), `config/` (tunables),
`tests/` + `tests/fixtures/`, `ui/`, root infra files. Principle: things that change
together live together; things that run at different times are separated.

**Q2. Config vs. code vs. secrets — what gets committed?**
A: Tunables → `config/models.yaml`, committed. Code → committed. Secrets → `.env`,
NEVER committed; only `.env.example` (same keys, dummy values) is. Commit the *shape*
of configuration, never its *sensitive contents*.

**Q3. What goes in .gitignore on day one, and why now?**
A: `.env`, `__pycache__/`, `.venv/`, data dirs, `*.sqlite`, cache dirs. Because
gitignore failures are one-way doors: a committed secret or huge file lives in history
forever. Prevention costs one file; cleanup costs a history rewrite.

**Q4. Why never hardcode model names, and what happens on an invalid model?**
A: Names churn, and model-per-role is an experiment variable for the eval harness —
must be changeable in exactly one place. On invalid model: fail LOUDLY pointing at the
config — never silently substitute. Silent fallback = a week of experiments on the
wrong model; a crash = five minutes. When measurement correctness is at stake, loud
failure beats graceful degradation.

**Q5. What other numbers belong in config?**
A: max_iterations, max_revisions, retrieval knobs (pubmed_max_results, vector_top_k,
max_chunks_total), embedding model + dimensions, pricing table. Litmus test: "would I
change this between two eval runs?"

**Q6. Runtime vs. dev-only dependencies — why split?**
A: Runtime: langgraph, openai, fastapi, httpx, pydantic, psycopg/pgvector, structlog,
pyyaml, pandas. Dev (`[dev]`): pytest, ruff. Docker installs runtime only (smaller
image); CI installs `.[dev]`. The split also documents intent.

**Q7. What do `make test` / `make lint` guarantee?**
A: Full suite green with NO network and NO secrets; ruff clean. Together = the
mechanical definition of "milestone done" — no room for fooling yourself.

**Q8. Why one Postgres for vectors AND checkpoints?**
A: Sized to the problem: one service, one connection string, one backup. A dedicated
vector DB adds ops burden with no benefit at ~1,000-chunk scale. Know the scale at
which I'd revisit (millions of vectors, high QPS similarity search).

**Q9. Why host port 5433, not 5432?**
A: Many dev machines already run a local Postgres on 5432 — avoids a confusing
collision on `docker compose up`. Inside the compose network it's still 5432.

**Q10. What does CI run on an empty project, and why set it up first?**
A: install `.[dev]`, ruff, pytest (even with zero tests). Every later milestone lands
on a working quality gate, and CI's own environment problems get solved before they
tangle with real code.

**Q11. What must CI never need?**
A: Secrets or live API/DB calls. Security (leaked CI secrets, fork PRs) + determinism
(flaky gates get ignored). This M0 rule is what forces the FakeLLM/fixture design in M2.

**Q12. Why YAML config instead of Python constants?**
A: Config-only diffs are reviewable as zero-logic changes; the file's hash can key
experiments; hard boundary — code reads config, never contains it.

**Q13. `.env` vs `.env.example`?**
A: `.env` = real secrets, gitignored. `.env.example` = same keys, dummy values,
committed — executable onboarding documentation (`cp .env.example .env`). They must
never drift.

**What the build did differently from my expectations:**
- (fill in after reviewing M0)

**Open questions I asked Claude Code / still have:**
- (fill in)

---

## M1 — Data foundation (PubMed client, chunking, vector store)

**My sketch (before build):**
- How should the PubMed client behave when NCBI rate-limits or goes down?
- Where does chunk size live, and what happens at chunk boundaries (overlap? why?)?
- Why is the embedder injected into the vector store instead of imported by it?
- Which parts can be unit-tested without any network, and how?
- (my answers...)

**What the build did differently:**
-

**Explain-out-loud answers (after build):**
- Why does the XML parser skip abstract-less articles?
- Why is `chunk_text` a pure function?
-

---

## M2 — Baseline RAG + checkpointing

**My sketch (before build):**
- What fields does the graph state need for retrieve → synthesize → final answer?
- What exactly should a checkpoint capture, and when is it written?
- How do citations get from retrieved chunks into the final answer?
- How do I test a graph whose nodes call an LLM, without calling an LLM?
- (my answers...)

**What the build did differently:**
-

**Explain-out-loud answers:**
- Why keep the baseline graph forever?
- Citations-used vs. chunks-retrieved — why does the API return both?
-

---

## M3 — Supervisor + planner (HITL)

**My sketch (before build):**
- What actions can the supervisor choose? Which choices should the LLM make vs. code?
- How do I guarantee the graph can't loop forever?
- When is a question "ambiguous enough" to interrupt and ask the human?
- What happens to state while the graph is paused waiting for a human?
- (my answers...)

**What the build did differently:**
-

**Explain-out-loud answers:**
- The state machine drawing (do it from memory, tape it here)
- Why does an invalid LLM routing pick get overridden instead of retried?
-

---

## M4 — Analyst + critic (sandbox, grounding)

**My sketch (before build):**
- How does a critic check a draft — whole-draft judgment or something finer?
- What stops the reject→revise loop from running forever? (list every layer)
- What are the risks of executing LLM-written code, and what mitigates each?
- What should happen to an unsupported claim after the revision budget is spent?
- (my answers...)

**What the build did differently:**
-

**Explain-out-loud answers:**
- Prove the critic loop terminates.
- Why computed-not-asserted statistics?
- (after the critic rewrite exercise) What did the original handle that my rewrite missed?
-

---

## M5 — Serving + deploy

**My sketch (before build):**
- SSE or WebSockets — and why?
- What belongs in the result payload so an external eval harness can score runs?
- What should a mid-run crash look like from the client's point of view?
- (my answers...)

**What the build did differently:**
-

**Explain-out-loud answers:**
- What does "the contract is frozen" buy across two repos?
-

---

## Running list: design decisions I can defend

| Decision | Alternative rejected | Why |
|---|---|---|
| (add one per milestone as you go) | | |

## Numbers I can defend

- max_iterations = 12 because ...
- max_revisions = 2 because ...
- max_chunks_total = 24 because ...
- chunk_words = 350 / overlap 60 because ...
