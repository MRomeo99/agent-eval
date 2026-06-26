---
title: Agent Quality Platform — Overview
---

# Agent Quality Overview

Quality dashboard for AI chat and voice agents. Scores updated daily via the eval pipeline.

```sql client_summary
SELECT
    client_id,
    industry,
    eval_date,
    avg_accuracy,
    avg_groundedness,
    avg_completeness,
    retrieval_hit_rate,
    kb_present_rate,
    question_count,
    regression_flag
FROM quality_metrics.fct_agent_quality
ORDER BY eval_date DESC, avg_groundedness ASC
```

## Clients with Active Regressions

```sql regressions
SELECT
    client_id,
    industry,
    eval_date,
    avg_accuracy,
    avg_groundedness,
    avg_completeness
FROM quality_metrics.fct_agent_quality
WHERE regression_flag = true
ORDER BY eval_date DESC
LIMIT 20
```

<Alert status="warning">
  {regressions.length} client(s) have active quality regressions this week.
</Alert>

<DataTable data={regressions} />

## Platform Quality Trend — Accuracy (Last 30 Days)

```sql accuracy_trend
SELECT
    eval_date,
    AVG(avg_accuracy) AS mean_accuracy,
    AVG(avg_groundedness) AS mean_groundedness,
    AVG(avg_completeness) AS mean_completeness
FROM quality_metrics.fct_agent_quality
WHERE eval_date >= CURRENT_DATE - INTERVAL '30 days'
GROUP BY eval_date
ORDER BY eval_date ASC
```

<LineChart
    data={accuracy_trend}
    x=eval_date
    y={["mean_accuracy", "mean_groundedness", "mean_completeness"]}
    title="Mean Quality Scores — All Clients"
    yMin=0
    yMax=1
/>

## All Clients — Sorted by Groundedness (Worst First)

```sql clients_by_groundedness
SELECT
    client_id,
    industry,
    eval_date,
    ROUND(avg_accuracy, 3) AS accuracy,
    ROUND(avg_groundedness, 3) AS groundedness,
    ROUND(avg_completeness, 3) AS completeness,
    ROUND(retrieval_hit_rate, 3) AS hit_rate,
    question_count,
    regression_flag
FROM quality_metrics.fct_agent_quality
WHERE eval_date = (SELECT MAX(eval_date) FROM quality_metrics.fct_agent_quality)
ORDER BY avg_groundedness ASC
```

<DataTable
    data={clients_by_groundedness}
    rows=20
    search=true
/>
