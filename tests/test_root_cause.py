"""Tests for root cause analysis pipeline (TDD)."""

import pytest
from unittest.mock import patch, MagicMock
from datetime import date


def test_root_cause_returns_structured_object():
    """run_root_cause_analysis must return a RootCause with required fields."""
    with patch("eval.root_cause.query_duckdb") as mock_query, patch(
        "eval.root_cause.get_langfuse_model_versions"
    ) as mock_versions:
        mock_query.side_effect = [35.0, 0.65, -0.15]
        mock_versions.return_value = ["gemini-2.5-flash"]

        from eval.root_cause import run_root_cause_analysis, RootCause

        result = run_root_cause_analysis("client-001", date(2026, 6, 26))

    assert isinstance(result, RootCause)
    assert result.client_id == "client-001"
    assert result.primary_cause is not None
    assert "avg_fact_age_days" in result.evidence


def test_stale_facts_identified_as_primary_cause():
    """High avg_fact_age_days must yield 'stale_facts' as primary cause."""
    with patch("eval.root_cause.query_duckdb") as mock_query, patch(
        "eval.root_cause.get_langfuse_model_versions"
    ) as mock_versions:
        # High age = stale facts
        mock_query.side_effect = [60.0, 0.65, -0.05]
        mock_versions.return_value = ["gemini-2.5-flash"]

        from eval.root_cause import run_root_cause_analysis

        result = run_root_cause_analysis("client-001", date(2026, 6, 26))

    assert result.primary_cause == "stale_facts"


def test_low_hit_rate_identified_as_primary_cause():
    """Large negative hit_rate_delta must yield 'low_retrieval_quality'."""
    with patch("eval.root_cause.query_duckdb") as mock_query, patch(
        "eval.root_cause.get_langfuse_model_versions"
    ) as mock_versions:
        mock_query.side_effect = [5.0, 0.65, -0.30]  # big drop in hit rate
        mock_versions.return_value = ["gemini-2.5-flash"]

        from eval.root_cause import run_root_cause_analysis

        result = run_root_cause_analysis("client-001", date(2026, 6, 26))

    assert result.primary_cause == "low_retrieval_quality"


def test_evidence_contains_all_required_fields():
    """evidence dict must contain avg_fact_age_days, hit_rate_delta, model_versions."""
    with patch("eval.root_cause.query_duckdb") as mock_query, patch(
        "eval.root_cause.get_langfuse_model_versions"
    ) as mock_versions:
        mock_query.side_effect = [10.0, 0.85, -0.02]
        mock_versions.return_value = ["gemini-2.5-flash"]

        from eval.root_cause import run_root_cause_analysis

        result = run_root_cause_analysis("client-001", date(2026, 6, 26))

    assert "avg_fact_age_days" in result.evidence
    assert "hit_rate_delta" in result.evidence
    assert "model_versions" in result.evidence


def test_healthy_metrics_yield_no_issue():
    """When all metrics are healthy, primary_cause must be 'none'."""
    with patch("eval.root_cause.query_duckdb") as mock_query, patch(
        "eval.root_cause.get_langfuse_model_versions"
    ) as mock_versions:
        mock_query.side_effect = [8.0, 0.92, 0.02]
        mock_versions.return_value = ["gemini-2.5-flash"]

        from eval.root_cause import run_root_cause_analysis

        result = run_root_cause_analysis("client-001", date(2026, 6, 26))

    assert result.primary_cause == "none"
