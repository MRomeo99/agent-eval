"""Root cause analysis pipeline — traces quality regressions to data layer."""

import os
from dataclasses import dataclass, field
from datetime import date

import duckdb

STALE_FACTS_THRESHOLD_DAYS = 30
HIT_RATE_DELTA_THRESHOLD = -0.20
DUCKDB_PATH = os.environ.get("DUCKDB_PATH", "./data/quality_metrics.duckdb")


@dataclass
class RootCause:
    client_id: str
    primary_cause: str
    evidence: dict = field(default_factory=dict)


def query_duckdb(sql: str, params: list | None = None) -> float:
    """Execute a scalar DuckDB query and return the float result."""
    conn = duckdb.connect(DUCKDB_PATH)
    try:
        result = conn.execute(sql, params or []).fetchone()
        return float(result[0]) if result and result[0] is not None else 0.0
    finally:
        conn.close()


def get_langfuse_model_versions(client_id: str, eval_date: date) -> list[str]:
    """Return distinct model names used for this client on the eval date."""
    conn = duckdb.connect(DUCKDB_PATH)
    try:
        rows = conn.execute(
            "SELECT DISTINCT model_name FROM raw_langfuse_scores "
            "WHERE client_id = ? AND CAST(created_at AS DATE) = ? "
            "AND model_name IS NOT NULL",
            [client_id, eval_date],
        ).fetchall()
        return [r[0] for r in rows] if rows else []
    except Exception:
        return []
    finally:
        conn.close()


def determine_primary_cause(
    avg_age: float,
    hit_rate_delta: float,
) -> str:
    """Return the most likely root cause given key signals."""
    if avg_age > STALE_FACTS_THRESHOLD_DAYS:
        return "stale_facts"
    if hit_rate_delta < HIT_RATE_DELTA_THRESHOLD:
        return "low_retrieval_quality"
    return "none"


def run_root_cause_analysis(client_id: str, eval_date: date) -> RootCause:
    """
    Given a client and eval date, determine which data layer caused any regression.
    Queries DuckDB gold models and Langfuse trace metadata.
    """
    avg_age = query_duckdb(
        "SELECT avg(staleness) FROM fct_agent_quality "
        "WHERE client_id = ? AND eval_date = ?",
        [client_id, str(eval_date)],
    )

    kb_count = query_duckdb(
        "SELECT avg_groundedness FROM fct_agent_quality "
        "WHERE client_id = ? AND eval_date = ?",
        [client_id, str(eval_date)],
    )

    hit_rate_delta = query_duckdb(
        "SELECT avg_hit_rate_this_week - avg_hit_rate_last_week "
        "FROM fct_retrieval_trends WHERE client_id = ?",
        [client_id],
    )

    model_versions = get_langfuse_model_versions(client_id, eval_date)

    primary_cause = determine_primary_cause(avg_age, hit_rate_delta)

    return RootCause(
        client_id=client_id,
        primary_cause=primary_cause,
        evidence={
            "avg_fact_age_days": avg_age,
            "kb_groundedness": kb_count,
            "hit_rate_delta": hit_rate_delta,
            "model_versions": model_versions,
        },
    )
