# CLAUDE.md — Agent Eval Platform

This file is the source of truth for AI assistants working on this project.
Read it fully before writing any code, creating any file, or suggesting any
change. Every architectural decision, stack choice, integration pattern, and
quality bar is documented here.

---

## What this project is

**Agent Eval Platform** is a production-grade observability and evaluation
system for AI chat and voice agents. It answers three questions that neither
beacon-lakehouse nor client-fact-library answer:

1. **Are the agents giving correct answers?** — End-to-end automated evals
   using LLM-as-a-judge, not just retrieval precision. The full answer quality
   is scored, not just whether the right fact was retrieved.

2. **When quality degrades, why?** — A root cause pipeline that traces a bad
   agent answer back to its source: stale facts, wrong retrieval source type,
   prompt drift, or model behavior change.

3. **Is quality trending up or down over time?** — Longitudinal score
   dashboards built from Langfuse trace data, surfaced as dbt gold models in
   DuckDB and visualized in Evidence.dev.

**How it fits the portfolio:** This project sits above beacon-lakehouse and
client-fact-library and consumes both. Beacon-lakehouse provides structured
operational context (client metrics, lead counts, spend). Client-fact-library
provides the knowledge retrieval layer (facts, confidence scores, source types).
Agent Eval Platform is the quality layer that asks: given all that data, are
the agents actually performing well?

Together the three projects tell a complete AI data platform story:
- beacon-lakehouse: trusted structured data layer
- client-fact-library: trusted unstructured knowledge layer
- agent-eval-platform: quality and observability layer

**Resume signal:** LLM-as-a-judge evaluation pipelines, Langfuse
instrumentation and scoring, root cause data pipelines, longitudinal quality
dashboards, eval-gated CI. This is among the most in-demand senior AI data
engineering skill sets in 2026 and almost no portfolio demonstrates it as a
data engineering project.

---

## Domain

Same local-business marketing platform as beacon-lakehouse and
client-fact-library. AI agents (chat and voice) answer questions on behalf of
local business clients — law firms, dental practices, home services, med spas.

The eval platform evaluates these agents by:
1. Simulating realistic user questions per client per industry
2. Calling the agent (or a simulated agent) and capturing the trace
3. Scoring the response on multiple dimensions via Langfuse
4. Storing scores as time-series data in DuckDB
5. Surfacing quality trends in an Evidence.dev dashboard

All demo agent interactions use a mock agent server that calls client-fact-
library's retrieval API. No real agent infrastructure is required to run
the project.

---

## Stack — every choice is deliberate

### Observability & eval — Langfuse (self-hosted, required)
- **Why:** Open-source, MIT-licensed, self-hostable via Docker Compose. Runs
  locally with zero cloud accounts. Provides traces, spans, LLM-as-a-judge
  evaluators, code evaluators, datasets, experiments, and a scoring API — all
  in one platform. Strong resume keyword in AI engineering.
- **Version:** Langfuse v3. Requires the full Docker Compose stack (see below).
- **Key Langfuse concepts used in this project:**
  - **Traces:** one trace per agent interaction (one user question → one answer)
  - **Observations/Spans:** child spans for retrieval, LLM call, response
    formatting — each scored independently
  - **Scores:** numeric scores (0.0–1.0) attached to traces and observations
    for answer quality, factual accuracy, retrieval relevance, hallucination
  - **Datasets:** curated Q&A pairs per client industry used for offline eval
  - **Experiments:** run the agent against a dataset, compare score distributions
    across versions
  - **LLM-as-a-judge evaluators:** configured in Langfuse UI, run
    asynchronously on observations matching filter criteria
  - **Code evaluators:** deterministic checks (JSON validity, source type
    presence, confidence threshold) run on retrieval observations
- **Self-hosted Docker stack (6 services):**
  ```
  langfuse-web     (port 3000 — UI + API)
  langfuse-worker  (port 3030 — async eval jobs)
  ClickHouse       (8123 — OLAP analytics, trace storage)
  MinIO            (9090 — object storage for multi-modal traces)
  Redis            (6379 — queue + cache)
  PostgreSQL       (5432 — relational metadata)
  ```
- **Swap path to prod:** Langfuse Cloud. Change `LANGFUSE_BASE_URL` env var.
  All SDK code is identical.
- **Do not** use LangSmith, Helicone, or any other observability platform.
  Langfuse is the primary. Document the swap path to Langfuse Cloud in ADR 001.

### LLM judge — Portkey (same pattern as client-fact-library)
- The judge LLM calls go through Portkey using the same virtual key and prompt
  management pattern established in client-fact-library.
- A dedicated judge prompt is saved in the Portkey Prompt Library:
  `PORTKEY_PROMPT_JUDGE_ID` — contains the rubric, scoring instructions, and
  model config for the judge.
- Default judge model: `gemini-2.5-flash` (fast, cheap, strong at rubric
  following). Fallback: `gpt-4o-mini`.
- The judge is deliberately a different model than the agent being evaluated —
  document this in ADR 003.

### Metrics storage — DuckDB + dbt
- Langfuse stores raw traces and scores in ClickHouse (internal). This project
  pulls scores from the Langfuse API and lands them in DuckDB as time-series
  data for longitudinal analysis and dashboard consumption.
- dbt models transform raw Langfuse score exports into gold-layer quality
  metrics — same pattern as beacon-lakehouse.
- This reuse is intentional and should be called out in the README: the same
  dbt + DuckDB pattern from beacon-lakehouse powers the quality metrics layer
  here.

### Dashboard — Evidence.dev
- **Why:** Evidence.dev renders a static markdown-based analytics dashboard
  from DuckDB queries. Zero config, runs locally, produces beautiful output.
  Different from beacon-lakehouse's Dagster UI — shows variety in the portfolio.
- **Swap path to prod:** Any BI tool that connects to DuckDB or Snowflake
  (Metabase, Superset, Lightdash).
- **Do not** use Streamlit. Evidence.dev is the choice — document why in ADR.

### Orchestration — Prefect
- Consistent with client-fact-library. Daily eval pipeline runs as a
  scheduled Prefect flow.
- Flows: `run_daily_eval`, `export_langfuse_scores`, `run_dbt_quality_models`

### Mock agent server
- A FastAPI server that simulates an AI agent. It calls client-fact-library's
  `GET /facts/{client_id}?q=...` endpoint, formats the retrieved facts into
  a response using an LLM call (via Portkey), and returns the answer.
- Every interaction is instrumented with Langfuse's `@observe()` decorator so
  traces are captured automatically.
- This mock agent is what the eval pipeline runs against. It makes the project
  self-contained — no external agent infrastructure needed.

---

## Langfuse instrumentation pattern

All agent interactions must be fully traced. Use the `@observe()` decorator
pattern throughout the mock agent:

```python
from langfuse import observe
from langfuse.openai import openai  # or Portkey-compatible wrapper

@observe()
def retrieve_facts(client_id: str, question: str) -> list[dict]:
    """Span: retrieval — scored by code evaluator for source type presence"""
    response = requests.get(
        f"http://localhost:8001/facts/{client_id}",
        params={"q": question, "limit": 5}
    )
    return response.json()["results"]

@observe()
def generate_answer(question: str, facts: list[dict]) -> str:
    """Span: LLM generation — scored by LLM-as-a-judge for answer quality"""
    # Portkey call via prompt ID
    ...

@observe(name="agent_interaction")
def agent_interaction(client_id: str, question: str) -> AgentResponse:
    """Root trace — one per user question"""
    facts = retrieve_facts(client_id, question)
    answer = generate_answer(question, facts)
    return AgentResponse(answer=answer, sources=facts)
```

Key instrumentation requirements:
- Root trace tagged with `client_id`, `industry`, `question_category`
- Retrieval span includes `source_types` returned, `fact_count`, `top_score`
  as metadata
- Generation span includes `model`, `fact_count_used`, `prompt_tokens`
- All metadata fields that the evaluators need must be on the observation —
  evaluators can only access what's on the matched observation

---

## Evaluation dimensions — what we score

### Dimension 1: Answer quality (LLM-as-a-judge)
**Evaluator type:** LLM-as-a-judge, observation-level, targets generation span

**Rubric (lives in Portkey prompt, referenced by `PORTKEY_PROMPT_JUDGE_ID`):**
```
Given the user's question and the agent's answer, score the answer on:

ACCURACY (0–1): Is the answer factually consistent with the provided facts?
  1.0 = fully accurate, no contradictions
  0.5 = partially accurate, minor inconsistency
  0.0 = factually wrong or contradicts the source facts

COMPLETENESS (0–1): Does the answer address what the user actually asked?
  1.0 = fully addresses the question
  0.5 = partially addresses it
  0.0 = misses the point entirely

GROUNDEDNESS (0–1): Is every claim in the answer supported by a retrieved fact?
  1.0 = all claims grounded in facts
  0.5 = mostly grounded, one unsupported claim
  0.0 = answer contains hallucinated information
```

Each dimension is a separate Langfuse score — not a single composite. This
enables root cause analysis: a low groundedness score with high accuracy
indicates the model is hallucinating correct information rather than retrieving
it, which points to a retrieval problem, not a model problem.

### Dimension 2: Retrieval relevance (code evaluator)
**Evaluator type:** Code evaluator, observation-level, targets retrieval span

Deterministic checks:
- `retrieval_hit`: did any retrieved fact have `score > 0.75`? (boolean)
- `kb_present`: for questions that should trigger KB facts, does the response
  include a `knowledge_base` source type? (boolean)
- `source_diversity`: how many distinct `source_type` values appeared? (numeric)
- `staleness`: max `fact_age_days` across returned facts (numeric)

### Dimension 3: Latency (code evaluator)
**Evaluator type:** Code evaluator, observation-level, targets root trace

- `total_latency_ms`: end-to-end latency (numeric)
- `retrieval_latency_ms`: time spent in retrieval span (numeric)
- `generation_latency_ms`: time spent in LLM call (numeric)

Latency scores are stored in Langfuse AND exported to DuckDB for trend analysis.

### Dimension 4: Regression detection (CI gate)
Run against the Langfuse dataset via `langfuse.run_experiment()` in CI. Fails
the build if:
- Mean `accuracy` score < 0.80
- Mean `groundedness` score < 0.75
- `kb_present` rate < 0.90 for KB-triggering questions

---

## Langfuse datasets — the ground truth

Two datasets live in Langfuse (created via SDK, committed as JSON seed files):

### Dataset 1: `industry_qa_dental` (25 items)
Questions a patient might ask a dental practice's chat agent. Each item has:
- `input`: the question
- `expected_fact_types`: list of fact types the retrieval should return
- `expected_source_types`: whether KB, website, or document facts should appear
- `expected_answer_contains`: key phrases the answer must include

### Dataset 2: `industry_qa_legal` (25 items)
Questions a prospective client might ask a law firm's agent. Same schema.

### Dataset seed file format: `seeds/datasets/industry_qa_dental.json`
```json
[
  {
    "input": "Do you offer payment plans for braces?",
    "metadata": {
      "question_category": "pricing",
      "expected_fact_types": ["pricing", "conditional"],
      "expected_source_types": ["knowledge_base"],
      "expected_answer_contains": ["payment", "financing", "CareCredit"]
    }
  }
]
```

Datasets are seeded into Langfuse via `make seed-datasets`. The seed script
creates the datasets in Langfuse using the Python SDK if they don't exist,
or updates existing items if they do. This makes the datasets version-controlled
in the repo while living in Langfuse at runtime.

---

## DuckDB + dbt quality metrics layer

After each daily eval run, scores are exported from Langfuse's API and loaded
into DuckDB as bronze → gold models:

### Bronze: `raw_langfuse_scores`
```sql
-- one row per score event from Langfuse API
client_id, session_id, trace_id, observation_id,
score_name, score_value, score_type,
model_name, question_category, source_types,
created_at
```

### Silver: `stg_eval_scores`
Typed, deduplicated, normalized. Joins score name to dimension
(accuracy, groundedness, completeness, retrieval_hit, etc.).

### Gold: `fct_agent_quality`
```sql
-- one row per client per day per eval dimension
client_id, industry, eval_date,
avg_accuracy, avg_groundedness, avg_completeness,
retrieval_hit_rate, kb_present_rate,
avg_total_latency_ms, p99_total_latency_ms,
question_count, regression_flag
```

`regression_flag` is set when any dimension drops more than 0.10 points
week-over-week. This is the alert signal surfaced in the Evidence.dev dashboard.

---

## Evidence.dev dashboard

The dashboard (`dashboard/`) is an Evidence.dev project that queries DuckDB
gold models directly. Required pages:

**`index.md` — Platform quality overview**
- Sparkline: accuracy trend last 30 days across all clients
- Table: clients sorted by groundedness score (worst first)
- Alert banner: clients with `regression_flag = true` this week

**`client/[client_id].md` — Per-client deep dive**
- Line chart: all four quality dimensions over time
- Bar chart: retrieval source type distribution (KB vs website vs document)
- Table: lowest-scoring questions this week with fact_age_days and source_types
- Root cause panel: if groundedness is low, show avg `fact_age_days`;
  if `kb_present` is low, show KB record count

**`experiments.md` — Experiment comparison**
- Table: all Langfuse experiment runs with mean scores per dimension
- Highlight: which experiment run had the best groundedness
- Link to Langfuse UI for drill-down

---

## Root cause pipeline — the data engineering differentiator

This is what makes the project senior-level. When a client's quality score
drops, the root cause pipeline traces the degradation to a specific data layer:

```python
@task
def run_root_cause_analysis(client_id: str, eval_date: date) -> RootCause:
    """
    Given a quality regression, determine which data layer caused it.
    Returns a structured root cause object with evidence.
    """
    # Check 1: Are facts stale? (client-fact-library signal)
    avg_age = query_duckdb(
        "SELECT avg(fact_age_days) FROM fct_agent_quality "
        "WHERE client_id = ? AND eval_date = ?",
        [client_id, eval_date]
    )

    # Check 2: Is KB coverage low? (KB record count from client-fact-library)
    kb_count = query_qdrant_payload_count(
        client_id=client_id,
        source_type="knowledge_base"
    )

    # Check 3: Did the retrieval hit rate drop? (Langfuse score trend)
    hit_rate_delta = query_duckdb(
        "SELECT avg_hit_rate_this_week - avg_hit_rate_last_week "
        "FROM fct_retrieval_trends WHERE client_id = ?",
        [client_id]
    )

    # Check 4: Did the model change? (Langfuse trace metadata)
    model_versions = get_langfuse_model_versions(client_id, eval_date)

    return RootCause(
        client_id=client_id,
        primary_cause=determine_primary_cause(avg_age, kb_count, hit_rate_delta),
        evidence={
            "avg_fact_age_days": avg_age,
            "kb_record_count": kb_count,
            "hit_rate_delta": hit_rate_delta,
            "model_versions": model_versions,
        }
    )
```

Root cause results are written back to DuckDB and surfaced in the Evidence.dev
per-client dashboard. This closes the loop: quality dashboard → regression
alert → root cause → link to the specific data layer that needs fixing.

---

## File structure

```
agent-eval-platform/
├── agent/
│   ├── mock_agent.py             # FastAPI mock agent server
│   ├── retrieval.py              # calls client-fact-library API
│   └── generator.py              # LLM answer generation via Portkey
├── eval/
│   ├── runner.py                 # Langfuse experiment runner
│   ├── evaluators/
│   │   ├── answer_quality.py     # LLM-as-a-judge score submission
│   │   ├── retrieval_checks.py   # code evaluator: hit rate, KB presence
│   │   └── latency_checks.py     # code evaluator: latency thresholds
│   └── root_cause.py             # root cause analysis pipeline
├── ingest/
│   ├── langfuse_exporter.py      # pull scores from Langfuse API → DuckDB
│   └── score_schema.py           # Pydantic models for score records
├── transform/
│   └── quality_metrics/          # dbt project
│       ├── dbt_project.yml
│       ├── models/
│       │   ├── staging/
│       │   │   └── stg_eval_scores.sql
│       │   └── marts/
│       │       ├── fct_agent_quality.sql
│       │       └── fct_retrieval_trends.sql
│       └── contracts/
├── pipeline/
│   ├── flows.py                  # Prefect flows
│   └── tasks.py                  # Prefect tasks
├── dashboard/                    # Evidence.dev project
│   ├── index.md
│   ├── pages/
│   │   ├── client/[client_id].md
│   │   └── experiments.md
│   └── sources/
│       └── duckdb.yaml           # Evidence.dev DuckDB connector
├── seeds/
│   ├── datasets/
│   │   ├── industry_qa_dental.json
│   │   └── industry_qa_legal.json
│   └── seed_langfuse_datasets.py # creates datasets in Langfuse via SDK
├── tests/
│   ├── test_evaluators.py
│   ├── test_root_cause.py
│   ├── test_exporter.py
│   └── test_mock_agent.py
├── docs/
│   └── adr/
│       ├── 001-langfuse-self-hosted.md
│       ├── 002-evidence-over-streamlit.md
│       ├── 003-judge-model-separation.md
│       └── 004-score-dimensions-not-composite.md
├── .github/
│   └── workflows/
│       └── ci.yml
├── docker-compose.yml            # Langfuse v3 stack + project services
├── Makefile
├── pyproject.toml
├── .env.example
├── SETUP.md
├── CLAUDE.md
└── README.md
```

---

## Docker Compose strategy

The Langfuse v3 stack requires 6 services. The project's own services add 3
more. The `docker-compose.yml` combines all of them:

```
# Langfuse v3 stack (from official langfuse docker-compose.yml)
langfuse-web        :3000
langfuse-worker     :3030
clickhouse          :8123
minio               :9090
redis               :6379
postgres            :5432  (shared with mock agent if needed)

# Project services
mock-agent          :8002  (the FastAPI mock agent)
prefect-server      :4200
evidence-dev        :3001  (dashboard dev server)
```

Required env vars for Langfuse self-host (generated on `make setup`):
```bash
NEXTAUTH_SECRET=       # openssl rand -base64 32
SALT=                  # openssl rand -base64 16
ENCRYPTION_KEY=        # openssl rand -hex 32
LANGFUSE_BASE_URL=http://localhost:3000
LANGFUSE_PUBLIC_KEY=pk-lf-local
LANGFUSE_SECRET_KEY=sk-lf-local
```

`make setup` generates these automatically and writes them to `.env`.
Document this clearly in SETUP.md — it's the most common first-run failure.

---

## Makefile — required targets

```makefile
make setup          # generate Langfuse secrets, write .env, first-time only
make up             # docker compose up -d (all services)
make down           # docker compose down
make seed-datasets  # create Langfuse datasets from JSON seed files
make run-eval       # run full eval pipeline against mock agent
make export-scores  # pull Langfuse scores → DuckDB
make transform      # dbt run + dbt test (quality metrics models)
make dashboard      # start Evidence.dev dev server
make pipeline       # run-eval + export-scores + transform (daily run)
make test           # pytest
make lint           # ruff + black check
make ci-eval        # run experiment against Langfuse dataset, fail on regression
make reset          # tear down all volumes and start fresh
```

---

## SETUP.md — required content

### Step 1 — Generate secrets
```bash
make setup   # writes LANGFUSE secrets to .env automatically
```

### Step 2 — Start all services
```bash
make up
# Wait ~60 seconds for Langfuse to initialize (ClickHouse is slow to start)
# Verify: open http://localhost:3000 — Langfuse UI should be visible
```

### Step 3 — Configure Portkey judge prompt
- Create a prompt in Portkey Prompt Library named `agent-judge`
- Paste the rubric from SETUP.md Appendix A
- Set model: `gemini-2.5-flash`, temperature: 0.1
- Copy prompt ID → add to `.env` as `PORTKEY_PROMPT_JUDGE_ID=pp-...`

### Step 4 — Seed datasets
```bash
make seed-datasets  # creates dental and legal Q&A datasets in Langfuse
```

### Step 5 — Run the eval pipeline
```bash
make pipeline
# Opens: http://localhost:3000 (Langfuse traces)
# Opens: http://localhost:3001 (Evidence.dev dashboard)
```

---

## Architecture Decision Records

**ADR 001 — Langfuse self-hosted over Langfuse Cloud / LangSmith**
Context: needed an observability and eval platform that runs locally with zero
cloud accounts and zero cost for a public portfolio project.
Decision: Langfuse v3 self-hosted via Docker Compose. MIT-licensed, full
feature parity with cloud, ClickHouse-backed analytics.
Tradeoff: v3 requires 6 Docker services — higher local resource usage than
pgvector or SQLite alternatives. Minimum ~4GB RAM for the full stack.
Swap path to prod: change `LANGFUSE_BASE_URL` to Langfuse Cloud URL. All SDK
code is identical.

**ADR 002 — Evidence.dev over Streamlit for the quality dashboard**
Context: needed a dashboard that could visualize longitudinal quality trends
from DuckDB without Python UI code.
Decision: Evidence.dev. Markdown-based, queries DuckDB directly, produces
static dashboards, zero Python UI code, beautiful defaults.
Tradeoff: less flexible than Streamlit for interactive widgets. Acceptable —
the dashboard is read-only quality monitoring, not an interactive tool.
Swap path: any BI tool with a DuckDB connector (Metabase, Lightdash).

**ADR 003 — Judge model must differ from agent model**
Context: using the same model to evaluate its own outputs introduces self-
serving bias — models tend to rate their own outputs higher.
Decision: agent uses `gemini-2.5-flash` as default; judge uses `gemini-2.5-
flash` via a separate Portkey prompt with explicit rubric constraints. In
production, prefer a stronger model (claude-opus or gpt-4o) as judge.
Tradeoff: adds cost — every agent interaction generates a judge call. Mitigated
by sampling in production (evaluate 10% of live traces).
Swap path: change `PORTKEY_PROMPT_JUDGE_ID` to point to a prompt configured
with a different model — zero code changes.

**ADR 004 — Separate score dimensions, not a single composite score**
Context: a single "quality score" of 0.82 tells you nothing is wrong but not
why. Root cause analysis requires dimension-level scores.
Decision: four separate Langfuse scores per trace: `accuracy`,
`groundedness`, `completeness`, `retrieval_hit`. Each is a named score on the
relevant observation.
Tradeoff: 4x the Langfuse score volume. Acceptable — ClickHouse handles
aggregation at scale, and the diagnostic value justifies the overhead.

---

## README structure — required sections in order

1. **Badge row** — CI, Python version, license, Langfuse, Evidence.dev
2. **One-sentence description** — what it evaluates and why it matters
3. **Architecture diagram** — mock agent → Langfuse traces → score export →
   DuckDB → Evidence.dev. Label every tool and data flow.
4. **Portfolio context** — one paragraph explaining how this sits above
   beacon-lakehouse and client-fact-library as the quality layer
5. **"What this demonstrates"** — LLM-as-a-judge pipelines, Langfuse
   instrumentation, root cause data pipelines, longitudinal eval dashboards,
   CI-gated regression detection
6. **Quick start** — `make setup`, `make up`, `make seed-datasets`,
   `make pipeline` — then screenshots of Langfuse UI and Evidence.dev dashboard
7. **Evaluation dimensions** — table of all four score dimensions with rubric
   summaries and example score values
8. **Root cause pipeline** — explain the logic, show a sample RootCause object
9. **Quality dashboard** — screenshots of Evidence.dev pages, explain the
   `regression_flag` alert
10. **Langfuse datasets** — explain the 50 ground truth Q&A pairs, how they
    were authored, how experiments use them
11. **CI eval gate** — explain the thresholds, show a failing CI example
12. **Production swap path** — self-hosted Langfuse → Langfuse Cloud, DuckDB →
    Snowflake, Evidence.dev → Lightdash
13. **Project structure** — file tree
14. **License** — MIT

---

## Shine checklist

- [ ] `make setup && make up && make pipeline` runs clean on a fresh clone
- [ ] Langfuse UI is accessible at localhost:3000 after `make up`
- [ ] Traces visible in Langfuse UI after `make run-eval`
- [ ] All four score dimensions appear on each trace in Langfuse
- [ ] Evidence.dev dashboard accessible at localhost:3001 after `make dashboard`
- [ ] `regression_flag` appears correctly on the dashboard for a seeded bad run
- [ ] Root cause pipeline correctly identifies stale facts as cause when
      `fact_age_days` is high
- [ ] `make ci-eval` fails when scores are below threshold (test with a bad prompt)
- [ ] `make ci-eval` passes with the canonical prompt configuration
- [ ] README has screenshots of both Langfuse UI and Evidence.dev dashboard
- [ ] README has a sample RootCause object with evidence fields populated
- [ ] README quality metrics table has real numbers from a demo run
- [ ] All 4 ADRs complete with all required sections
- [ ] Langfuse dataset seed files committed to `seeds/datasets/`
- [ ] Judge prompt rubric in SETUP.md Appendix A
- [ ] `make setup` generates all Langfuse secrets without manual intervention
- [ ] `.env.example` committed with all required keys and placeholder values
- [ ] No hardcoded secrets, model names, or Langfuse project IDs in code
- [ ] MIT license present

---

## GitHub profile framing

Repo description:
> AI agent observability & eval platform — Langfuse · LLM-as-a-judge · DuckDB · dbt · Evidence.dev · Prefect

Profile README framing:
> **Agent Eval Platform** — Quality and observability layer for AI chat/voice
> agents. LLM-as-a-judge scoring across four dimensions, root cause pipelines
> tracing regressions to the data layer, and longitudinal quality dashboards.
> Sits above beacon-lakehouse and client-fact-library as the capstone of a
> complete AI data platform.

Pin all three projects together. The profile narrative:
> "I build complete AI data platforms — structured analytical data
> (beacon-lakehouse), unstructured knowledge retrieval (client-fact-library),
> and agent quality observability (agent-eval-platform)."

---

## Questions an AI should ask before writing any code

1. Which component are we building — mock agent, eval runner, score exporter,
   dbt models, or dashboard?
2. Are we targeting Langfuse self-hosted (local) or Langfuse Cloud?
3. Which eval dimension are we implementing — answer quality, retrieval checks,
   or latency?
4. Are we writing a new evaluator, a new dbt model, or a new dashboard page?
5. Should the output be tested against seeded demo data or mock data?

Do not assume scope. A request to "write the eval runner" could mean the
Langfuse experiment runner, the Prefect flow, or the CI script. Confirm.
