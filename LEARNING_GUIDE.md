# LEARNING_GUIDE — clinical-evidence-agent

A milestone-by-milestone path to *owning* this codebase: what to read, what to do, what
to be able to explain afterward. Work through it in order; each milestone assumes the
previous. Budget: ~10 hrs/week ≈ one milestone block per week.

**Ground rule:** for every milestone, read the *test file first* (it states what the
system guarantees), then the implementation (how it delivers it). The docstrings carry
the design reasoning on purpose — read them as part of the code.

**Companion habit:** keep a `NOTES.md` where you answer each "Explain out loud" prompt
in your own words. That file becomes your interview prep.

---

## Week 0 — Run it before you read it (~2 h)

- [ ] `python -m venv .venv && source .venv/bin/activate && pip install -e ".[dev]"`
- [ ] `pytest` — 36 green. This is your safety net for every exercise below.
- [ ] Work HUMAN_TODO.md items 1–2: `.env` keys, `docker compose up -d postgres`, `make ingest`.
- [ ] `python -m agent.search_cli "statins primary prevention"` — see both retrieval sources.
- [ ] `make demo` — one real run; watch the node-by-node trace print.
- [ ] `make serve` → http://localhost:8000 — ask a question, watch steps stream.
      Then ask something vague ("Do statins help?") to trigger the clarification pause.
- [ ] Skim README.md and BUILD_REPORT.md end to end. Don't read `agent/` yet.

You now know what the system does. Everything below is about *why it's built this way*.

---

## Block 1 — M0+M1: config discipline & the data layer

**Read (tests first):** `tests/test_config.py`, `tests/test_pubmed.py`,
`tests/test_chunking.py` → then `config/models.yaml`, `agent/config.py`,
`agent/tools/pubmed.py`, `agent/tools/vectorstore.py`, `ingestion/chunk_and_embed.py`.
Also: `git show <M0-sha>` and `git show <M1-sha>` (`git log --oneline --reverse`).

**Do:**
- [ ] Change `chunk_words` to 200 in `ingestion/chunk_and_embed.py`, re-run
      `pytest tests/test_chunking.py`, and predict *before running* which test breaks. Revert.
- [ ] Add a fourth K value (k=20) to retrieval config end to end (models.yaml →
      config.py). Notice how little code changes — that's the point of config discipline.
- [ ] In `parse_efetch_xml`, find the line that skips abstract-less articles. Delete it,
      run `pytest tests/test_pubmed.py`, read the failure, restore it.

**Explain out loud:**
- Why does no file except `config/models.yaml` name an OpenAI model?
- Why is the embedder *injected* into `PgVectorStore` instead of imported by it?
- Why pgvector instead of a dedicated vector database, for this project?

## Block 2 — M2: typed state, checkpointing, the baseline

**Read:** `tests/test_baseline_graph.py` → `agent/state.py`, `agent/tools/llm.py`,
`agent/nodes/retriever.py`, `agent/nodes/synthesizer.py`, `agent/nodes/finalize.py`,
`agent/graph.py`, `tests/fakes.py`.

**Do:**
- [ ] Trace one field: follow `retrieved_chunks` from retriever → synthesizer prompt →
      citation extraction in finalize. Write the three hops down.
- [ ] In `state.py`, change `trace` from an accumulating (`operator.add`) field to a
      plain list. Run the graph tests; observe what breaks and why reducers exist.
- [ ] Kill your network (or point PubMed at a bad URL in a REPL) and re-run `make demo`:
      find the "degraded" note in the trace. Read the code path that produced it.
- [ ] Study `FakeLLM` in `tests/fakes.py` until you can answer: why a *queue* that
      fails on unexpected calls, instead of a stub that always returns something?

**Explain out loud:**
- What exactly is written at a checkpoint, and what does `GET /runs/{id}` replay?
- Why does the citations list come from `[n]` markers in the answer, while
  `retrieved_chunks` still carries everything that was retrieved? (Hint: the eval
  harness needs *available* vs *used*.)
- Why keep the two-node baseline graph forever instead of deleting it?

## Block 3 — M3: the supervisor & the human-in-the-loop (densest week)

**Read:** `tests/test_supervisor.py`, `tests/test_planner.py` →
`agent/nodes/supervisor.py` (twice), `agent/nodes/planner.py`, the `build_graph`
wiring in `agent/graph.py`.

**Do:**
- [ ] Hand-draw the state machine from `allowed_actions()`: nodes = states, edges =
      transitions. Mark the ONE place the LLM has a real choice. This diagram is an
      interview whiteboard answer — keep it.
- [ ] Set `max_iterations: 2` in models.yaml, run `make demo`, watch
      `failed_gracefully` happen politely. Revert.
- [ ] Make `allowed_actions` return `[plan]` unconditionally and run the test suite —
      count how many guarantees one function was holding up. Revert.
- [ ] Trace the interrupt round-trip in `tests/test_planner.py`: why is the same
      planner output enqueued twice? (Answer: on resume, the node re-executes from the
      top.) Confirm by reading `planner.py`'s comment.

**Explain out loud:**
- "The LLM chooses only where judgment exists; invariants live in code." Give the
  concrete example (analyze-vs-synthesize) and the concrete counter-example (an
  out-of-set routing pick gets logged and overridden).
- Why does an invariant-only transition skip the LLM call entirely? Two reasons —
  one is cost, what's the other?
- Walk through interrupt() → checkpoint → `POST /runs/{id}/resume` end to end.

## Block 4 — M4: the critic & the sandbox (do the rewrite here)

**Read:** `tests/test_full_graph.py` (especially the planted-hallucination test),
`tests/test_sandbox.py`, `tests/test_analyst.py` → `agent/nodes/critic.py`,
`agent/nodes/analyst.py`, `agent/tools/sandbox.py`.

**Do:**
- [ ] **The rewrite exercise (the single highest-value hour in this guide):**
      `git mv agent/nodes/critic.py /tmp/critic_original.py`, then rewrite it from
      scratch using only `tests/test_full_graph.py` + the supervisor's expectations as
      your spec. When your version passes the suite, `diff` it against the original.
      Whatever the original handles that yours didn't — that's the lesson.
- [ ] Follow one hallucination through the system: draft with bogus claim → critic
      verdict → `critic_feedback` in state → synthesizer's revision prompt branch →
      second verdict. Six hops; write them down.
- [ ] Answer from the code, then verify: what happens on rejection #3? (The
      approve-with-reservations path — and why looping forever or hard-failing were
      both rejected. BUILD_REPORT decision #1.)
- [ ] Run `python -c "from agent.tools.sandbox import run_python;
      print(run_python('import socket; socket.socket()'))"` — then read the sandbox
      docstring's honest-limitations paragraph. Interviewers respect stated limits
      more than claimed perfection.

**Explain out loud:**
- Why claim-level checking instead of asking "is this draft good?"
- Why does the analyst *execute* code for statistics instead of letting the LLM state
  them? What class of error does that eliminate?
- Prove the critic loop terminates. (Revision budget + delete-flagged-claims pass +
  approve-with-reservations + outer iteration cap — know all four layers.)

## Block 5 — M5: serving, streaming, the frozen contract

**Read:** `tests/test_api.py` → `agent/api.py`, `ui/index.html` (skim), `Dockerfile`,
`docker-compose.yml`.

**Do:**
- [ ] `curl -N -X POST localhost:8000/query -H 'Content-Type: application/json'
      -d '{"question":"Do statins reduce cardiovascular events?"}'` — watch raw SSE.
- [ ] Rename `retrieved_chunks` to `chunks` in `_result_payload`, run `pytest`, read
      the "frozen contract violated" failure, revert. Now you know why the eval repo
      can trust this API.
- [ ] Deploy it (HUMAN_TODO item 4). A public URL changes every conversation about
      this project from hypothetical to demo.

**Explain out loud:**
- Why SSE and not WebSockets? Why is the graph a lazy singleton in `api.py`?
- What does "the contract is frozen" buy you when two repos evolve independently?
- Why does a mid-run crash still emit a result event pointing at `GET /runs/{id}`?

---

## After the agent: the companion repo

Move to `clinical-evidence-evals` and let its HUMAN_TODO drive you — the golden-set
review and the 30 calibration labels are not chores, they ARE the learning: you'll
internalize retrieval metrics and judge design by *doing* them. Read
`evals/thresholds.py` last; derived thresholds + bootstrap CI is the most
senior-sounding five minutes in your whole portfolio.

## The six ideas this project exists to teach

| # | Idea | Where it lives | Interview question it answers |
|---|---|---|---|
| 1 | Agents as state machines; invariants in code, judgment in the LLM | `state.py`, `supervisor.py` | "How do you make agents reliable?" |
| 2 | Checkpointing & resumability | `graph.py`, `/runs/{id}` | "What happens when it crashes mid-run?" |
| 3 | Structured outputs for control flow | `llm.py`, every node | "How do you make LLM outputs dependable?" |
| 4 | Claim-level grounding with a bounded revision loop | `critic.py`, `finalize.py` | "How do you handle hallucination?" |
| 5 | Testing LLM systems without LLMs | `tests/fakes.py` | "How do you test something non-deterministic?" |
| 6 | Cost/latency as design inputs | `models.yaml`, the caps | "How would this behave in production?" |

## Final self-test (do this cold, out loud, ~20 min)

1. Whiteboard the full graph from memory, including every terminal state.
2. "A user reports a wrong answer. Walk me through your debugging." (Trace →
   retrieved_chunks → was it retrieval or generation? → critic verdict → eval case.)
3. "Why multi-agent at all? Prove it's better than one prompt." (The baseline graph +
   the eval harness's comparison numbers — never argue this from vibes.)
4. Defend three numbers: iteration cap 12, revision cap 2, max_chunks_total 24.
5. What would you build next, and what would you *remove*? (Having a removal answer
   signals more seniority than any addition.)
