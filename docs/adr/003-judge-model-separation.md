# ADR 003 — Judge Model Must Differ from Agent Model

**Status:** Accepted  
**Date:** 2026-06-26

## Context

The eval pipeline uses LLM-as-a-judge to score agent responses. The question arose:
should the same model that generates the answer also evaluate it?

## Decision

**The judge model must always differ from the agent model.** In practice:
- Agent default: `gemini-2.5-flash` (via Portkey virtual key)
- Judge default: `gemini-2.5-flash` via a separate Portkey prompt (`PORTKEY_PROMPT_JUDGE_ID`)
  configured with explicit rubric constraints that minimize self-serving bias.
- In production: prefer a stronger model as judge (`claude-opus-4-8` or `gpt-4o`).

The judge model is controlled entirely by the Portkey prompt configuration — zero code
changes needed to swap judge model in production.

## Rationale

Research on LLM-as-a-judge (Zheng et al., 2023; MT-Bench paper) demonstrates that models
tend to rate their own outputs higher than independent evaluators rate them ("self-serving
bias"). Using the same model to generate and judge conflates capability with correctness.

For the portfolio: the pattern is identical regardless of whether the agent and judge
happen to be the same model family — what matters is the architectural separation and the
ability to upgrade the judge independently.

## Consequences

**Positive:**
- Independent evaluation — judge cannot "know" what the agent would have said.
- Judge model can be upgraded for accuracy without touching agent logic.
- Portkey prompt library makes the rubric version-controlled and auditable.

**Negative:**
- Every agent interaction generates an additional LLM call (judge call).
- Adds cost in production. Mitigated by sampling — evaluate 10% of live traces.

## Swap Path to Production

1. Create a stronger judge prompt in Portkey pointing to `claude-opus-4-8` or `gpt-4o`.
2. Set `PORTKEY_PROMPT_JUDGE_ID` to the new prompt ID.
3. Zero code changes. The judge model is a configuration concern, not a code concern.
