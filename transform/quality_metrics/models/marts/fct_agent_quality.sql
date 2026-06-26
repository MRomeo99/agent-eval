-- Gold: one row per client per day per eval dimension — main quality metrics table
{{
    config(
        materialized='table',
        description='Aggregated agent quality metrics per client per day'
    )
}}

WITH quality_scores AS (
    SELECT
        client_id,
        industry,
        eval_date,
        AVG(CASE WHEN dimension = 'accuracy' THEN score_value END) AS avg_accuracy,
        AVG(CASE WHEN dimension = 'completeness' THEN score_value END) AS avg_completeness,
        AVG(CASE WHEN dimension = 'groundedness' THEN score_value END) AS avg_groundedness,
        AVG(CASE WHEN dimension = 'retrieval_hit' THEN score_value END) AS retrieval_hit_rate,
        AVG(CASE WHEN dimension = 'kb_present' THEN score_value END) AS kb_present_rate,
        AVG(CASE WHEN dimension = 'staleness' THEN score_value END) AS avg_staleness,
        AVG(CASE WHEN dimension = 'total_latency_ms' THEN score_value END) AS avg_total_latency_ms,
        PERCENTILE_CONT(0.99) WITHIN GROUP (
            ORDER BY CASE WHEN dimension = 'total_latency_ms' THEN score_value END
        ) AS p99_total_latency_ms,
        COUNT(DISTINCT trace_id) AS question_count
    FROM {{ ref('stg_eval_scores') }}
    GROUP BY client_id, industry, eval_date
),

prev_week AS (
    SELECT
        client_id,
        eval_date,
        AVG(CASE WHEN dimension = 'accuracy' THEN score_value END) AS prev_accuracy,
        AVG(CASE WHEN dimension = 'groundedness' THEN score_value END) AS prev_groundedness,
        AVG(CASE WHEN dimension = 'completeness' THEN score_value END) AS prev_completeness
    FROM {{ ref('stg_eval_scores') }}
    GROUP BY client_id, eval_date
)

SELECT
    q.client_id,
    q.industry,
    q.eval_date,
    q.avg_accuracy,
    q.avg_completeness,
    q.avg_groundedness,
    q.retrieval_hit_rate,
    q.kb_present_rate,
    q.avg_staleness AS staleness,
    q.avg_total_latency_ms,
    q.p99_total_latency_ms,
    q.question_count,
    -- regression_flag: any dimension drops > 0.10 week-over-week
    CASE
        WHEN ABS(q.avg_accuracy - COALESCE(p.prev_accuracy, q.avg_accuracy)) > 0.10
          OR ABS(q.avg_groundedness - COALESCE(p.prev_groundedness, q.avg_groundedness)) > 0.10
          OR ABS(q.avg_completeness - COALESCE(p.prev_completeness, q.avg_completeness)) > 0.10
        THEN TRUE
        ELSE FALSE
    END AS regression_flag
FROM quality_scores q
LEFT JOIN prev_week p
    ON q.client_id = p.client_id
    AND q.eval_date = p.eval_date + INTERVAL '7 days'
