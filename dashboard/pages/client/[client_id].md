---
title: Client Quality Deep Dive
---

# Client Deep Dive: {params.client_id}

```sql client_quality
SELECT
    client_id,
    industry,
    eval_date,
    avg_accuracy,
    avg_groundedness,
    avg_completeness,
    retrieval_hit_rate,
    kb_present_rate,
    staleness,
    avg_total_latency_ms,
    question_count,
    regression_flag
FROM quality_metrics.fct_agent_quality
WHERE client_id = '${params.client_id}'
ORDER BY eval_date ASC
```

```sql latest
SELECT * FROM quality_metrics.fct_agent_quality
WHERE client_id = '${params.client_id}'
ORDER BY eval_date DESC
LIMIT 1
```

## Quality Dimensions Over Time

<LineChart
    data={client_quality}
    x=eval_date
    y={["avg_accuracy", "avg_groundedness", "avg_completeness", "retrieval_hit_rate"]}
    title="Quality Dimensions — {params.client_id}"
    yMin=0
    yMax=1
/>

## Current Metrics

<BigValue data={latest} value=avg_accuracy title="Accuracy" />
<BigValue data={latest} value=avg_groundedness title="Groundedness" />
<BigValue data={latest} value=avg_completeness title="Completeness" />
<BigValue data={latest} value=retrieval_hit_rate title="Retrieval Hit Rate" />

## Retrieval Source Type Distribution

```sql source_distribution
SELECT
    eval_date,
    retrieval_hit_rate,
    kb_present_rate,
    ROUND(avg_total_latency_ms, 0) AS avg_latency_ms
FROM quality_metrics.fct_agent_quality
WHERE client_id = '${params.client_id}'
ORDER BY eval_date DESC
LIMIT 30
```

<BarChart
    data={source_distribution}
    x=eval_date
    y={["retrieval_hit_rate", "kb_present_rate"]}
    title="Retrieval Quality Over Time"
    yMin=0
    yMax=1
/>

## Root Cause Analysis

```sql root_cause_signals
SELECT
    eval_date,
    staleness,
    ROUND(avg_total_latency_ms, 0) AS avg_latency_ms,
    regression_flag
FROM quality_metrics.fct_agent_quality
WHERE client_id = '${params.client_id}'
ORDER BY eval_date DESC
LIMIT 10
```

<DataTable data={root_cause_signals} />

{#if latest[0].regression_flag}
<Alert status="error">
**Regression Detected** — Quality dropped more than 0.10 points week-over-week.

Possible causes:
- High staleness ({latest[0].staleness} avg fact age days) → check client-fact-library freshness
- Low KB presence rate ({latest[0].kb_present_rate}) → check Qdrant KB record count
- Check [Langfuse UI](http://localhost:3000) for trace-level detail
</Alert>
{/if}
