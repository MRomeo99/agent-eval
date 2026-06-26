---
title: Experiment Comparison
---

# Experiment Runs

Compare Langfuse experiment runs across eval dimensions to track agent quality over versions.

```sql experiment_runs
SELECT
    client_id,
    industry,
    eval_date AS run_date,
    ROUND(avg_accuracy, 3) AS accuracy,
    ROUND(avg_groundedness, 3) AS groundedness,
    ROUND(avg_completeness, 3) AS completeness,
    ROUND(retrieval_hit_rate, 3) AS retrieval_hit_rate,
    question_count,
    regression_flag
FROM quality_metrics.fct_agent_quality
ORDER BY eval_date DESC
LIMIT 50
```

## All Experiment Runs

<DataTable
    data={experiment_runs}
    rows=20
    search=true
/>

## Best Groundedness Run

```sql best_groundedness
SELECT
    client_id,
    eval_date,
    ROUND(avg_groundedness, 3) AS groundedness
FROM quality_metrics.fct_agent_quality
ORDER BY avg_groundedness DESC
LIMIT 1
```

<BigValue
    data={best_groundedness}
    value=groundedness
    title="Best Groundedness Score"
    description="Highest groundedness across all experiment runs"
/>

## Score Distribution by Dimension

```sql score_dist
SELECT
    eval_date,
    ROUND(AVG(avg_accuracy), 3) AS accuracy,
    ROUND(AVG(avg_groundedness), 3) AS groundedness,
    ROUND(AVG(avg_completeness), 3) AS completeness,
    ROUND(AVG(retrieval_hit_rate), 3) AS retrieval_hit_rate
FROM quality_metrics.fct_agent_quality
GROUP BY eval_date
ORDER BY eval_date DESC
LIMIT 30
```

<BarChart
    data={score_dist}
    x=eval_date
    y={["accuracy", "groundedness", "completeness", "retrieval_hit_rate"]}
    title="Dimension Scores by Run Date"
    yMin=0
    yMax=1
/>

> For detailed trace drill-down, open [Langfuse UI](http://localhost:3000).
