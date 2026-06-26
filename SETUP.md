# Setup Guide — Agent Eval Platform

This guide walks through a complete local setup from a fresh clone to a running
eval pipeline with Langfuse traces and an Evidence.dev quality dashboard.

**Prerequisites:** Docker Desktop, Python 3.11+, Node.js 18+ (for Evidence.dev), `make`

---

## Step 1 — Generate Secrets

```bash
make setup
# Writes .env with generated NEXTAUTH_SECRET, SALT, ENCRYPTION_KEY
# Only runs once — safe to re-run (skips if .env exists)
```

---

## Step 2 — Start All Services

```bash
make up
# Starts: Langfuse web + worker, ClickHouse, MinIO, Redis, PostgreSQL, mock-agent
# Wait ~60 seconds for ClickHouse to initialize (it's the slowest to start)
```

Verify: open http://localhost:3000 — the Langfuse UI should be visible.
Login: `admin@local.dev` / `admin123`

---

## Step 3 — Configure Portkey Judge Prompt

1. Create an account at [Portkey.ai](https://portkey.ai) (free tier works)
2. Add a Gemini virtual key (you need a Google AI Studio API key)
3. In Portkey Prompt Library, create a new prompt named `agent-judge`
4. Paste the rubric from **Appendix A** below
5. Set model: `gemini-2.5-flash`, temperature: `0.1`
6. Copy the prompt ID (format: `pp-...`)
7. Add to `.env`:
   ```
   PORTKEY_API_KEY=your-portkey-api-key
   PORTKEY_VIRTUAL_KEY_GEMINI=your-gemini-virtual-key
   PORTKEY_PROMPT_JUDGE_ID=pp-your-judge-prompt-id
   ```

---

## Step 4 — Point to Client-Fact-Library

The mock agent calls `client-fact-library`'s retrieval API. If running locally:

```bash
FACT_LIBRARY_BASE_URL=http://localhost:8001  # already in .env.example
```

If not running client-fact-library, the mock agent will return `502` errors for
retrieval. The eval pipeline will skip those items and continue.

---

## Step 5 — Seed Datasets

```bash
make seed-datasets
# Creates industry_qa_dental and industry_qa_legal datasets in Langfuse (50 items total)
```

---

## Step 6 — Run the Full Pipeline

```bash
make pipeline
# Runs: run-eval → export-scores → transform
# Opens: http://localhost:3000 (Langfuse traces)

make dashboard
# Opens: http://localhost:3001 (Evidence.dev dashboard)
```

---

## Common Issues

**ClickHouse takes >60s to start**
Normal on first run. `docker compose logs clickhouse` to watch progress.
`make up` is idempotent — re-run if services aren't healthy.

**`make seed-datasets` fails with connection error**
Langfuse hasn't finished initializing. Wait 30 more seconds and retry.

**`make run-eval` returns 0 questions scored**
- Check mock agent is running: `curl http://localhost:8002/health`
- Check Langfuse is up: `curl http://localhost:3000/api/public/health`
- Check `.env` has valid `PORTKEY_*` values

**`make export-scores` returns 0 records**
No scores in Langfuse yet. Run `make run-eval` first.

**`make transform` fails with "table not found"**
Run `make export-scores` first to populate the `raw_langfuse_scores` bronze table.

---

## Resetting Everything

```bash
make reset
# Tears down all Docker volumes and deletes local DuckDB file
# Then: make setup && make up && make seed-datasets && make pipeline
```

---

## Appendix A — Judge Prompt Rubric

Paste this into Portkey Prompt Library for the `agent-judge` prompt:

```
You are an expert evaluator for AI agent responses.
Score the provided answer on three dimensions. Return ONLY a JSON object with no other text.

ACCURACY (0-1): Is the answer factually consistent with the provided facts?
  1.0 = fully accurate, no contradictions
  0.5 = partially accurate, minor inconsistency
  0.0 = factually wrong or contradicts the source facts

COMPLETENESS (0-1): Does the answer address what the user actually asked?
  1.0 = fully addresses the question
  0.5 = partially addresses it
  0.0 = misses the point entirely

GROUNDEDNESS (0-1): Is every claim in the answer supported by a retrieved fact?
  1.0 = all claims grounded in facts
  0.5 = mostly grounded, one unsupported claim
  0.0 = answer contains hallucinated information

Return exactly: {"accuracy": <float>, "completeness": <float>, "groundedness": <float>}

QUESTION: {{question}}

FACTS USED BY THE AGENT:
{{facts}}

AGENT ANSWER: {{answer}}
```

Model config: `gemini-2.5-flash`, temperature `0.1`, max_tokens `128`.
