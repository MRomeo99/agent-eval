"""Tests for the Langfuse score exporter (TDD)."""

import pytest
from unittest.mock import patch, MagicMock, call
from datetime import datetime


MOCK_SCORES = [
    {
        "id": "score-1",
        "traceId": "trace-001",
        "observationId": "obs-001",
        "name": "accuracy",
        "value": 0.9,
        "source": "API",
        "createdAt": "2026-06-26T10:00:00Z",
        "trace": {
            "metadata": {
                "client_id": "client-001",
                "industry": "dental",
                "question_category": "pricing",
            }
        },
        "observation": {
            "metadata": {
                "model": "gemini-2.5-flash",
                "source_types": ["knowledge_base"],
            }
        },
    },
    {
        "id": "score-2",
        "traceId": "trace-001",
        "observationId": "obs-001",
        "name": "groundedness",
        "value": 0.85,
        "source": "API",
        "createdAt": "2026-06-26T10:00:00Z",
        "trace": {
            "metadata": {
                "client_id": "client-001",
                "industry": "dental",
                "question_category": "pricing",
            }
        },
        "observation": {
            "metadata": {
                "model": "gemini-2.5-flash",
                "source_types": ["knowledge_base"],
            }
        },
    },
]


def test_score_schema_validates_valid_record():
    """ScoreRecord must accept a valid score dict without error."""
    from ingest.score_schema import ScoreRecord

    record = ScoreRecord(
        score_id="score-1",
        trace_id="trace-001",
        observation_id="obs-001",
        score_name="accuracy",
        score_value=0.9,
        score_type="NUMERIC",
        client_id="client-001",
        industry="dental",
        question_category="pricing",
        model_name="gemini-2.5-flash",
        source_types=["knowledge_base"],
        created_at=datetime(2026, 6, 26, 10, 0, 0),
    )
    assert record.score_name == "accuracy"
    assert record.score_value == 0.9


def test_score_schema_rejects_score_above_one():
    """ScoreRecord must reject score_value > 1.0."""
    from pydantic import ValidationError
    from ingest.score_schema import ScoreRecord

    with pytest.raises(ValidationError):
        ScoreRecord(
            score_id="s",
            trace_id="t",
            observation_id="o",
            score_name="accuracy",
            score_value=1.5,  # invalid
            score_type="NUMERIC",
            client_id="c",
            industry="dental",
            question_category="pricing",
            model_name="gemini",
            source_types=[],
            created_at=datetime.now(),
        )


def test_fetch_scores_calls_langfuse_api():
    """fetch_scores_from_langfuse must call the Langfuse scores API endpoint."""
    with patch("ingest.langfuse_exporter.httpx") as mock_httpx:
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"data": MOCK_SCORES, "meta": {"totalItems": 2}}
        mock_httpx.get.return_value = mock_response

        from ingest.langfuse_exporter import fetch_scores_from_langfuse

        scores = fetch_scores_from_langfuse(limit=100)

    assert mock_httpx.get.called
    assert len(scores) == 2


def test_parse_scores_to_records():
    """parse_scores must convert raw Langfuse dicts to ScoreRecord list."""
    from ingest.langfuse_exporter import parse_scores

    records = parse_scores(MOCK_SCORES)

    assert len(records) == 2
    assert records[0].score_name == "accuracy"
    assert records[1].score_name == "groundedness"
    assert records[0].client_id == "client-001"


def test_load_scores_to_duckdb_inserts_rows():
    """load_to_duckdb must insert all records into the duckdb table."""
    from ingest.score_schema import ScoreRecord
    from datetime import datetime

    records = [
        ScoreRecord(
            score_id="s1",
            trace_id="t1",
            observation_id="o1",
            score_name="accuracy",
            score_value=0.9,
            score_type="NUMERIC",
            client_id="client-001",
            industry="dental",
            question_category="pricing",
            model_name="gemini",
            source_types=["knowledge_base"],
            created_at=datetime(2026, 6, 26),
        )
    ]

    with patch("ingest.langfuse_exporter.duckdb") as mock_duckdb:
        mock_conn = MagicMock()
        mock_duckdb.connect.return_value = mock_conn

        from ingest.langfuse_exporter import load_to_duckdb

        load_to_duckdb(records, db_path=":memory:")

    assert mock_conn.execute.called


def test_export_pipeline_runs_end_to_end():
    """run_export must orchestrate fetch → parse → load without error."""
    with patch("ingest.langfuse_exporter.fetch_scores_from_langfuse") as mock_fetch, patch(
        "ingest.langfuse_exporter.load_to_duckdb"
    ) as mock_load:
        mock_fetch.return_value = MOCK_SCORES

        from ingest.langfuse_exporter import run_export

        run_export(db_path=":memory:")

    assert mock_fetch.called
    assert mock_load.called
    loaded_records = mock_load.call_args[0][0]
    assert len(loaded_records) == 2
