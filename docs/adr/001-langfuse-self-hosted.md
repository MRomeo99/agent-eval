# ADR 001 — Langfuse Self-Hosted over Langfuse Cloud / LangSmith

**Status:** Accepted  
**Date:** 2026-06-26

## Context

The project needed an observability and LLM evaluation platform that:
- Runs fully locally with zero cloud accounts or API spend
- Supports traces, spans, datasets, LLM-as-a-judge evaluators, and a scoring API
- Is portable to a production cloud environment without code changes
- Is open-source and publicly inspectable for a portfolio project

## Decision

**Langfuse v3 self-hosted via Docker Compose.** MIT-licensed, full-featured, backed by
ClickHouse for OLAP analytics at scale.

## Rationale

| Criterion | Langfuse Self-Host | Langfuse Cloud | LangSmith |
|---|---|---|---|
| Local-only dev | Yes | No | No |
| Cost for portfolio | $0 | $0 (limited) | $0 (limited) |
| Open source | Yes (MIT) | N/A | No |
| LLM-as-a-judge | Yes | Yes | Yes |
| Datasets + experiments | Yes | Yes | Yes |
| ClickHouse analytics | Yes | Yes | No (Postgres) |

LangSmith was ruled out: proprietary, requires LangChain SDK alignment, no self-hosted option.

## Consequences

**Positive:**
- Zero cost, zero cloud accounts, full feature parity with cloud.
- ClickHouse provides analytics throughput well beyond project needs.
- All SDK code is identical between self-hosted and cloud.

**Negative:**
- v3 requires 6 Docker services — ~4GB RAM minimum for the full stack.
- Slower first-run setup than a cloud-only tool.

## Swap Path to Production

Change one environment variable:
```bash
LANGFUSE_BASE_URL=https://cloud.langfuse.com  # was http://localhost:3000
```

All `langfuse.Langfuse()` SDK calls are identical. Zero code changes required.
