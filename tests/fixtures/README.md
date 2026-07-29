# Test fixtures

Everything in this directory is **synthetic or recorded**, and is used to keep the test
suite hermetic (no network, no API keys).

Two kinds of file live here:

- **Recorded** — real responses captured once from a live service (e.g. PubMed E-utilities
  XML) and committed verbatim. File name records the query and capture date.
- **Synthetic** — hand-written stand-ins (LLM completions, corpus chunks). These are
  labelled `synthetic_*` and every synthetic document says so in its own text.

Rules:

- Never invent a PMID, DOI, citation, or guideline document and present it as real. A
  synthetic abstract gets a synthetic, clearly-fake identifier (`SYNTH-0001`).
- Fixtures are committed; they are part of the test contract, not scratch data.
