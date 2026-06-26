# ADR 004 — Separate Score Dimensions, Not a Single Composite Score

**Status:** Accepted  
**Date:** 2026-06-26

## Context

Should the LLM judge return one composite "quality score" per trace, or separate
scores for each evaluation dimension?

## Decision

**Four separate named Langfuse scores per trace:**
- `accuracy` (0–1): factual consistency with retrieved facts
- `completeness` (0–1): does the answer address what was asked
- `groundedness` (0–1): are all claims supported by retrieved facts
- `retrieval_hit` (0–1): did retrieval return high-scoring facts

Each score is attached to the relevant observation (span) in Langfuse, not just the
root trace. This enables observation-level filtering in Langfuse evaluators.

## Rationale

A single composite score of 0.82 is uninformative. It tells you quality is acceptable
but not *why* it might degrade. Root cause analysis requires dimension-level signals:

| Pattern | Diagnosis |
|---|---|
| Low `groundedness`, high `accuracy` | Model is hallucinating correct info — not retrieving it. Retrieval problem. |
| Low `accuracy`, high `groundedness` | Facts themselves are wrong or stale. Data quality problem. |
| Low `completeness`, high `accuracy` | Prompt is too narrow in scope. Prompt engineering problem. |
| Low `retrieval_hit` | Retrieval layer is failing. Vector search or embedding problem. |

This dimension → root cause mapping is exactly what the Evidence.dev per-client
dashboard surfaces in the root cause panel.

## Consequences

**Positive:**
- 4× the diagnostic signal vs a composite score.
- Enables ClickHouse aggregation queries per dimension for trend analysis.
- Root cause pipeline can use dimension combinations as a decision tree.

**Negative:**
- 4× the Langfuse score volume per trace.
- Judge prompt must return structured JSON — requires reliable JSON output from judge LLM.
  (Mitigated by JSON mode / response format constraints via Portkey.)

## Score Volume Estimate

50 eval questions × 4 dimensions × daily runs = 200 scores/day.
ClickHouse handles this trivially. Even at 10× scale (500 questions), this is under
2,000 scores/day — well within ClickHouse's range.
