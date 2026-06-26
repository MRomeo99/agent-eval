-- Gold: retrieval trend metrics — hit rates this week vs last week per client
{{
    config(
        materialized='table',
        description='Retrieval quality trends for root cause analysis'
    )
}}

WITH weekly_hits AS (
    SELECT
        client_id,
        eval_date,
        AVG(CASE WHEN dimension = 'retrieval_hit' THEN score_value END) AS hit_rate,
        AVG(CASE WHEN dimension = 'kb_present' THEN score_value END) AS kb_present_rate,
        AVG(CASE WHEN dimension = 'source_diversity' THEN score_value END) AS avg_source_diversity,
        AVG(CASE WHEN dimension = 'staleness' THEN score_value END) AS avg_staleness_score
    FROM {{ ref('stg_eval_scores') }}
    GROUP BY client_id, eval_date
)

SELECT
    this_week.client_id,
    this_week.eval_date,
    this_week.hit_rate AS avg_hit_rate_this_week,
    COALESCE(last_week.hit_rate, this_week.hit_rate) AS avg_hit_rate_last_week,
    this_week.hit_rate - COALESCE(last_week.hit_rate, this_week.hit_rate) AS hit_rate_delta,
    this_week.kb_present_rate,
    this_week.avg_source_diversity,
    this_week.avg_staleness_score
FROM weekly_hits AS this_week
LEFT JOIN weekly_hits AS last_week
    ON this_week.client_id = last_week.client_id
    AND this_week.eval_date = last_week.eval_date + INTERVAL '7 days'
