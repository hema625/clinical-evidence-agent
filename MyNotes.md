

Test files:
----------

Milestone	Read these files in tests/ first
M1 (data)	test_pubmed.py, test_chunking.py, test_config.py
M2 (baseline)	test_baseline_graph.py
M3 (supervisor/planner)	test_supervisor.py, test_planner.py
M4 (analyst/critic)	test_full_graph.py, test_sandbox.py, test_analyst.py
M5 (API/UI)	test_api.py

Files:
-----
LEARNING_GUIDE.md
HUMAN_TODO.md
BUILD_REPORT.md,

README.md
CLAUDE.md
NOTES.md = your personal diary where you write what you learned.


1) Where is HUMAN_TODO.md?

It's inside the zip files I sent you. When you unzip clinical-evidence-agent.zip, look in the main folder — HUMAN_TODO.md sits right next to README.md. (The evals zip has its own HUMAN_TODO.md too.) It's simply a checklist of things only you can do because they need your accounts and passwords: add your OpenAI key, start the database, run the first real query, deploy to the internet. Your own new repo won't have this file — it belongs to the reference copy.


No problem — let me explain it simply.

First, an important point: that Week 0 checklist is done on the finished code from the zip (your reference/ copy), not on your new empty repo. The idea of Week 0 is: play with the finished product for two hours so you know what you're building, before you build your own. Like test-driving a car before assembling one.

Now each line in plain words:

Step 1: python -m venv .venv && source .venv/bin/activate && pip install -e ".[dev]"
This creates a private Python environment just for this project and installs everything the project needs (LangGraph, FastAPI, etc.) plus the developer tools (pytest, ruff). Think of it as: "set up the toolbox before touching the project."

Step 2: pytest — 36 green.
This runs the project's automatic self-checks. All 36 should pass. Why do this first? Because now you know the code works before you touch anything. Later, if you change something and a test fails, you know you caused it — not the code.

Step 3: .env keys, docker compose up -d postgres, make ingest.
Three small setup chores: put your OpenAI key in a file called .env (the app needs it to call the AI), start a database on your machine using Docker, and run make ingest, which downloads medical guideline documents and loads them into that database. This is the "knowledge" the assistant will search through.

Step 4: python -m agent.search_cli "statins primary prevention"
A tiny test: type a medical topic, and the system shows you what it can find — some results from PubMed (a live medical research website) and some from the documents you loaded in step 3. This proves the searching part works.

Step 5: make demo
The first full run. You give it a real question, and you watch each team member (planner, retriever, critic...) do its job one by one, printed in your terminal, ending with a final answer with citations. This is the "wow, it actually works" moment.

Step 6: make serve → open http://localhost:8000
Same thing but with a web page instead of a terminal — nicer to look at. You type a question and watch the agents work live. Then try a vague question like "Do statins help?" — the system should stop and ask you a question back ("statins for whom?"). That pause-and-ask-the-human feature is one of the project's special tricks.

Step 7: Skim README.md and BUILD_REPORT.md. Don't read the code yet.
Just read the two overview documents like you'd read a brochure. Don't open the Python files yet — at this point you'd drown in details. Code makes much more sense after you've seen what the system does.

That's all Week 0 is: install → check it works → feed it data → watch it answer questions → read the brochure. No studying, no coding — just getting familiar. After that, you go back to your own empty repo and start building your version with "build M0," and now every milestone you build corresponds to something you've already seen working.

If you get stuck on any single step (Docker not installed, an error message you don't understand), just paste the error here and I'll walk you through it.

M0 Questions and Answers:

Here they are — every M0 question with its answer. Quick suggestion for using this: cover the answers, say yours out loud first, then read mine. Even 30 seconds of attempting before reading doubles what sticks.

Q1. What folders does this project need, and what belongs in each?
A: agent/ (runtime code: graph, nodes, tools, API), ingestion/ (one-time data-loading scripts — separate because it runs on a different cadence than the server), config/ (tunable values), tests/ (with tests/fixtures/ for synthetic data), ui/ (static frontend), plus root-level infra files (Dockerfile, docker-compose.yml, Makefile, pyproject.toml). The organizing principle: things that change together live together, and things that run at different times (ingestion vs. serving) are separated.

Q2. Where should configuration live vs. code vs. secrets — and what gets committed?
A: Three tiers with different rules. Tunable values (model names, caps, k, prices) → config/models.yaml, committed — changing behavior shouldn't require editing code. Code → committed, obviously. Secrets (API keys, DB URLs with credentials) → environment variables via .env, never committed; only .env.example (same keys, dummy values) is committed as documentation. The rule of thumb: commit the shape of the configuration, never its sensitive contents.

Q3. What goes in .gitignore on day one, and why now?
A: .env, __pycache__/, .venv/, data directories (data/raw/, checkpoints), *.sqlite, cache dirs (.pytest_cache/, .ruff_cache/), egg-info. Why now: the worst gitignore failures are one-way doors — once a secret or a 500MB data file is committed, it's in the history forever even if you delete it later. Prevention costs one file; cleanup costs a history rewrite.

Q4. Why must model names never be hardcoded, and what happens when a configured model is invalid?
A: Model names churn every few months, and the model-per-role assignment is an experiment variable — the eval harness will later swap tiers per role and measure the difference, which only works if there's exactly one place to change them. On an invalid model: fail loudly with a message pointing at config/models.yaml — never silently substitute a default. A silent fallback means you could run a week of experiments on the wrong model without knowing; a crash costs you five minutes. When correctness of measurement is at stake, loud failure beats graceful degradation.

Q5. What other numbers belong in config rather than code?
A: Anything someone will want to change without a code review: max_iterations (supervisor cap), max_revisions (critic cap), retrieval knobs (pubmed_max_results, vector_top_k, max_chunks_total), embedding model + dimensions, and the pricing table for cost estimates. Litmus test: "would I want to change this between two eval runs?" If yes, it's config.

Q6. Which dependencies are runtime vs. dev-only, and why does the split matter?
A: Runtime: langgraph, openai, fastapi, uvicorn, httpx, pydantic, psycopg/pgvector, structlog, pyyaml, pandas. Dev-only ([dev] extra): pytest, ruff. The split matters because the Docker image installs only runtime deps — smaller image, smaller attack surface — while CI installs .[dev]. It also documents intent: anyone reading pyproject.toml knows ruff is tooling, not something the app imports.

Q7. What should make test and make lint guarantee?
A: make test → the whole suite passes with no network and no secrets (that's an M2+ concern, but the guarantee is declared now). make lint → ruff clean. Together they're the definition of "done" for every milestone — mechanical, not judgment-based, so you can't fool yourself.

Q8. What services does docker-compose need, and why one Postgres for both vectors and checkpoints?
A: Just Postgres (with the pgvector image) plus the app itself. One database for both because this is a portfolio deploy, not a hyperscale system: one service to provision, one connection string, one thing to back up. A dedicated vector DB adds an ops dependency without a measurable benefit at 1,000-chunk scale. The interview version: "I sized the infrastructure to the problem, and I can name the scale at which I'd revisit it."

Q9. Why map Postgres to host port 5433 instead of the default 5432?
A: Many developer machines already have a local Postgres occupying 5432. Binding the container to 5433 avoids a confusing port collision on docker compose up — a tiny choice that signals you've debugged this exact annoyance before. (Inside the compose network, containers still talk to it on 5432.)

Q10. What should CI run on an empty project, and why set it up before any code exists?
A: pip install .[dev], ruff check ., pytest — even when pytest collects zero tests. Setting it up first means every subsequent milestone lands on a working quality gate; retrofitting CI after five milestones means discovering all its environment problems at once, tangled with real code. Also, an M0 commit with green CI is the cheapest possible proof the pipeline itself works.

Q11. What must CI never need?
A: Secrets or network calls to OpenAI/PubMed/Postgres. Two reasons: security (a leaked CI secret in a public repo is a real incident, and PRs from forks can exfiltrate them) and determinism (a test that depends on a live API fails when the API hiccups, and a flaky gate trains everyone to ignore it). This constraint, declared at M0, is what later forces the FakeLLM/fixtures design in M2 — the testing architecture is a consequence of a CI rule.

Q12. Why is config/models.yaml YAML and not Python constants?
A: Three reasons: non-code artifacts can be diffed and reviewed as pure configuration changes ("this PR only touches config — no logic risk"); the eval harness can treat the file as an ablation axis and its hash as an experiment key; and it draws a hard boundary — code reads configuration, it doesn't contain it. Python constants blur that boundary the first time someone adds an if next to them.

Q13. What's the difference between .env and .env.example?
A: .env holds real secrets, is gitignored, and exists only on machines that run the app. .env.example holds the same keys with placeholder values, is committed, and serves as executable documentation: cp .env.example .env is the first setup step, and a new variable added to one must be added to the other. If they drift, onboarding breaks — which is why reviewing that pair stays part of reviewing any config change.

That's the full M0 set. Save it into your NOTES.md, and when Claude Code finishes M0, verify its output against these answers — anywhere the build differs from an answer here, one of the two needs explaining, and figuring out which is the exercise. Whenever you're ready for the M1 question set (PubMed client, chunking, vector store — where the questions get more interesting), just ask.

Simple Terms:

Q4 — Why never write model names inside the code? And what if the name is wrong?
Think of the AI model name (like "gpt-5.6-sol") as a phone number you'll dial. Phone numbers change. If you write the number in 20 different places in the code, updating it means hunting down all 20. So we write it in ONE settings file (models.yaml), and the code always looks it up there. And if the number turns out to be dead (OpenAI retired that model)? The program should stop with a clear error message, not quietly dial some other number. Because if it quietly uses a different model, you might run experiments for a week without realizing you're testing the wrong thing. A loud crash wastes 5 minutes; a silent switch wastes a week.

Q5 — What other numbers belong in the settings file?
Any number you might want to tweak later without touching code: how many rounds the system runs before giving up (12), how many times the critic can reject a draft (2), how many search results to fetch, how big text chunks are, what each model costs. Simple test: "might I want to change this to experiment?" If yes → settings file.

Q6 — Why split packages into "needed to run" vs. "needed only while developing"?
Your car needs an engine to drive, but the wrench you used to build it stays in the garage. Same here: the app needs LangGraph, FastAPI, etc. to run; but pytest and ruff are only tools you use while building. Keeping them separate means the final shipped app is smaller and cleaner — no wrenches in the trunk.

Q7 — What do make test and make lint promise?
They're your two quality checks, run with one short command each. make test = "all the automatic checks pass, without needing internet or passwords." make lint = "the code is clean and follows the style rules." A milestone is only "done" when both say yes. Because they're mechanical — pass or fail, no opinion — you can't accidentally convince yourself something works when it doesn't.

Q8 — Why one database for everything instead of two special ones?
This project stores two things: document search data and run save-points. You could use a fancy specialized database for each. But this is a small project — one ordinary Postgres database handles both easily. One thing to install, one thing to back up, one thing that can break. Rule: don't buy a truck to carry one grocery bag. (And know when you would need the truck: millions of documents.)

Q9 — Why port 5433 instead of the normal 5432?
A port is like an apartment number where a program lives on your computer. Postgres normally lives at "apartment 5432" — but many developers already have another Postgres living there. If our new one tries to move into the same apartment, you get a confusing conflict. So we put ours next door at 5433. Tiny choice, saves a headache.

Q10 — Why set up automatic checks (CI) before there's any code?
CI is a robot on GitHub that runs your tests every time you save your work. Setting it up on day one — even with zero tests — means the robot itself is proven working before real code arrives. If you wait until week 4 to set it up, you'll be debugging the robot AND your code at the same time. Install the smoke detector before you start cooking.

Q11 — What must the CI robot never need?
Your passwords/API keys, and the live internet services (OpenAI, PubMed). Two reasons: safety — a password stored in the robot can leak; and reliability — if tests call the real OpenAI, they fail whenever OpenAI hiccups, and a check that randomly fails is a check everyone learns to ignore. This one rule forces a nice design later: all tests use fake, pretend versions of the AI.

Q12 — Why is the settings file YAML and not just Python code?
YAML is a plain "list of settings" format — it can hold values but can't contain logic. That's the point. When a teammate changes a YAML file, you know instantly: "only settings changed, no behavior logic changed" — easy to review, safe to approve. If settings live in Python code, someone will eventually sneak an if statement in next to them, and now your "settings" secretly make decisions.

Q13 — What's the difference between .env and .env.example?
.env = your real keys and passwords. Stays only on your computer, never uploaded to GitHub. .env.example = the same list of setting names but with fake values (OPENAI_API_KEY=sk-...). This one IS uploaded, so any new person can see "ah, here's what I need to fill in," copy it to .env, and add their own real keys. One is the filled-in form (private); the other is the blank form (public).

Final Questions:

Draw the whole system on paper from memory — every agent and every way a run can end (success, graceful failure, waiting for the human).
Pretend a user got a wrong answer. Say the steps you'd take to find out why — was the problem in finding the documents, or in writing the answer?
Explain why you built six agents instead of one big prompt — and prove it with the numbers from Project 2, not just opinion.
Explain why three settings have the values they have: why the system gives up after 12 rounds, why the critic only rejects a draft twice, why only 24 document chunks go into the answer.
Say one thing you'd add next — and one thing you'd remove. (Knowing what to remove impresses interviewers more than knowing what to add.)

