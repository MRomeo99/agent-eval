-- Silver: typed, deduplicated, normalized score records from Langfuse export
{{
    config(
        materialized='view',
        description='Normalized Langfuse score records — one row per unique score event'
    )
}}

WITH deduped AS (
    SELECT
        score_id,
        trace_id,
        observation_id,
        score_name,
        score_value,
        score_type,
        client_id,
        industry,
        question_category,
        model_name,
        source_types,
        created_at,
        ROW_NUMBER() OVER (
            PARTITION BY score_id
            ORDER BY created_at DESC
        ) AS rn
    FROM {{ source('bronze', 'raw_langfuse_scores') }}
    WHERE score_id IS NOT NULL
      AND trace_id IS NOT NULL
      AND score_name IS NOT NULL
      AND score_value BETWEEN 0.0 AND 1.0
)

SELECT
    score_id,
    trace_id,
    observation_id,
    score_name,
    -- Normalize score dimension names
    CASE score_name
        WHEN 'accuracy'             THEN 'accuracy'
        WHEN 'completeness'         THEN 'completeness'
        WHEN 'groundedness'         THEN 'groundedness'
        WHEN 'retrieval_hit'        THEN 'retrieval_hit'
        WHEN 'kb_present'           THEN 'kb_present'
        WHEN 'source_diversity'     THEN 'source_diversity'
        WHEN 'staleness'            THEN 'staleness'
        WHEN 'total_latency_ms'     THEN 'total_latency_ms'
        WHEN 'retrieval_latency_ms' THEN 'retrieval_latency_ms'
        WHEN 'generation_latency_ms' THEN 'generation_latency_ms'
        ELSE score_name
    END AS dimension,
    score_value,
    score_type,
    client_id,
    industry,
    question_category,
    model_name,
    source_types,
    CAST(created_at AS DATE) AS eval_date,
    created_at
FROM deduped
WHERE rn = 1
