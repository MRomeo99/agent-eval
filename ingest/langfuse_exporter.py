"""Export Langfuse scores to DuckDB bronze table for downstream dbt models."""

import os
from datetime import datetime, timezone
from typing import Any

import duckdb
import httpx

from ingest.score_schema import ScoreRecord

LANGFUSE_BASE_URL = os.environ.get("LANGFUSE_BASE_URL", "http://localhost:3000")
LANGFUSE_PUBLIC_KEY = os.environ.get("LANGFUSE_PUBLIC_KEY", "pk-lf-local")
LANGFUSE_SECRET_KEY = os.environ.get("LANGFUSE_SECRET_KEY", "sk-lf-local")
DUCKDB_PATH = os.environ.get("DUCKDB_PATH", "./data/quality_metrics.duckdb")
BRONZE_TABLE = "raw_langfuse_scores"


def fetch_scores_from_langfuse(limit: int = 1000) -> list[dict]:
    """Fetch score records from the Langfuse /api/public/scores endpoint."""
    url = f"{LANGFUSE_BASE_URL}/api/public/scores"
    response = httpx.get(
        url,
        params={"limit": limit},
        auth=(LANGFUSE_PUBLIC_KEY, LANGFUSE_SECRET_KEY),
        timeout=30.0,
    )
    response.raise_for_status()
    data = response.json()
    return data.get("data", [])


def _safe_get(d: dict | None, *keys: str, default: Any = None) -> Any:
    """Safely navigate nested dict keys."""
    cur = d
    for k in keys:
        if not isinstance(cur, dict):
            return default
        cur = cur.get(k, default)
    return cur


def parse_scores(raw_scores: list[dict]) -> list[ScoreRecord]:
    """Convert raw Langfuse score dicts into validated ScoreRecord objects."""
    records = []
    for raw in raw_scores:
        trace_meta = _safe_get(raw, "trace", "metadata") or {}
        obs_meta = _safe_get(raw, "observation", "metadata") or {}

        raw_value = raw.get("value", 0.5)
        try:
            score_value = max(0.0, min(1.0, float(raw_value)))
        except (TypeError, ValueError):
            score_value = 0.5

        try:
            created_at = datetime.fromisoformat(
                raw.get("createdAt", "").replace("Z", "+00:00")
            )
        except ValueError:
            created_at = datetime.now(timezone.utc)

        source_types = obs_meta.get("source_types", [])
        if isinstance(source_types, str):
            source_types = [source_types]

        try:
            record = ScoreRecord(
                score_id=raw.get("id", ""),
                trace_id=raw.get("traceId", ""),
                observation_id=raw.get("observationId"),
                score_name=raw.get("name", ""),
                score_value=score_value,
                score_type=raw.get("source", "NUMERIC"),
                client_id=trace_meta.get("client_id", "unknown"),
                industry=trace_meta.get("industry", "unknown"),
                question_category=trace_meta.get("question_category", "general"),
                model_name=obs_meta.get("model"),
                source_types=source_types,
                created_at=created_at,
            )
            records.append(record)
        except Exception:
            continue

    return records


def _ensure_table(conn: duckdb.DuckDBPyConnection) -> None:
    conn.execute(f"""
        CREATE TABLE IF NOT EXISTS {BRONZE_TABLE} (
            score_id VARCHAR,
            trace_id VARCHAR,
            observation_id VARCHAR,
            score_name VARCHAR,
            score_value DOUBLE,
            score_type VARCHAR,
            client_id VARCHAR,
            industry VARCHAR,
            question_category VARCHAR,
            model_name VARCHAR,
            source_types VARCHAR[],
            created_at TIMESTAMPTZ,
            PRIMARY KEY (score_id)
        )
    """)


def load_to_duckdb(records: list[ScoreRecord], db_path: str | None = None) -> int:
    """Insert ScoreRecord objects into the DuckDB bronze table. Returns count inserted."""
    path = db_path or DUCKDB_PATH
    conn = duckdb.connect(path)
    _ensure_table(conn)

    inserted = 0
    for record in records:
        try:
            conn.execute(
                f"""
                INSERT INTO {BRONZE_TABLE} VALUES (
                    ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
                )
                ON CONFLICT (score_id) DO NOTHING
                """,
                [
                    record.score_id,
                    record.trace_id,
                    record.observation_id,
                    record.score_name,
                    record.score_value,
                    record.score_type,
                    record.client_id,
                    record.industry,
                    record.question_category,
                    record.model_name,
                    record.source_types,
                    record.created_at,
                ],
            )
            inserted += 1
        except Exception:
            continue

    conn.close()
    return inserted


def run_export(db_path: str | None = None) -> int:
    """Full pipeline: fetch → parse → load. Returns count of records loaded."""
    print("Fetching scores from Langfuse...")
    raw = fetch_scores_from_langfuse()
    print(f"  Fetched {len(raw)} raw scores.")

    records = parse_scores(raw)
    print(f"  Parsed {len(records)} valid score records.")

    count = load_to_duckdb(records, db_path=db_path)
    print(f"  Loaded {count} records into DuckDB.")
    return count


if __name__ == "__main__":
    run_export()
