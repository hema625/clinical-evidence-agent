# HUMAN_TODO

Steps only you can do — they need your accounts, credentials, or a running daemon.
Nothing in the test suite or CI depends on any of these; they gate the *real* runs.

## M0 — scaffold

- [ ] **Create your `.env`** — `cp .env.example .env`, then paste a real
      `OPENAI_API_KEY`. The file is gitignored; never commit it.
- [ ] *(Optional)* Register an **NCBI API key** at
      <https://account.ncbi.nlm.nih.gov/settings/> and set `NCBI_API_KEY`. It lifts the
      PubMed rate limit from 3 to 10 req/s. M1 works without it, just slower.
- [ ] **Start Docker Desktop**, then `make up` (`docker compose up -d postgres`).
      The daemon was not running during the M0 build, so compose was validated with
      `docker compose config` but never actually launched. First `up` also runs
      `ingestion/sql/001_extensions.sql`, which creates the `vector` extension.
- [ ] **Verify the health probe**: `make serve`, then open <http://localhost:8000/health>.
      Expect `{"status":"ok", ...}` with a `config_fingerprint`.
- [ ] **Confirm the model IDs** in `config/models.yaml` (`gpt-4.1`, `gpt-4.1-mini`,
      `text-embedding-3-small`) are available on your OpenAI account, and that the
      `pricing:` block still matches current list prices — `usage.cost_usd` in the
      frozen result contract is computed from it.
- [ ] *(Optional)* Install **Python 3.12** to match the reference runtime. The suite is
      green on the 3.11 interpreter already on this machine; Docker and CI both use 3.12.
- [ ] **Push to GitHub** to see CI run. It needs no secrets by design.

## Later milestones

- [ ] M1 — run the real ingestion once (`make ingest`); it costs a few cents in
      embedding calls.
- [ ] M5 — deployment credentials (Fly.io / Railway / Cloud Run) and the public URL.
