"""Tests for evaluators (TDD — tests written before implementation)."""

import pytest
from unittest.mock import patch, MagicMock


# ─── Retrieval checks ─────────────────────────────────────────────────────────

def test_retrieval_hit_true_when_high_score():
    """retrieval_hit must be True when any fact has score > 0.75."""
    from eval.evaluators.retrieval_checks import compute_retrieval_checks

    facts = [
        {"score": 0.80, "source_type": "knowledge_base", "fact_age_days": 5},
        {"score": 0.60, "source_type": "website", "fact_age_days": 10},
    ]
    result = compute_retrieval_checks(facts, expected_source_types=["knowledge_base"])

    assert result["retrieval_hit"] is True


def test_retrieval_hit_false_when_all_low_scores():
    """retrieval_hit must be False when all facts score <= 0.75."""
    from eval.evaluators.retrieval_checks import compute_retrieval_checks

    facts = [
        {"score": 0.50, "source_type": "website", "fact_age_days": 30},
        {"score": 0.40, "source_type": "document", "fact_age_days": 20},
    ]
    result = compute_retrieval_checks(facts, expected_source_types=["knowledge_base"])

    assert result["retrieval_hit"] is False


def test_kb_present_true_when_kb_source_returned():
    """kb_present must be True when expected source type appears in facts."""
    from eval.evaluators.retrieval_checks import compute_retrieval_checks

    facts = [
        {"score": 0.90, "source_type": "knowledge_base", "fact_age_days": 3},
    ]
    result = compute_retrieval_checks(facts, expected_source_types=["knowledge_base"])

    assert result["kb_present"] is True


def test_kb_present_false_when_no_kb_source():
    """kb_present must be False when knowledge_base source type not in facts."""
    from eval.evaluators.retrieval_checks import compute_retrieval_checks

    facts = [
        {"score": 0.85, "source_type": "website", "fact_age_days": 2},
    ]
    result = compute_retrieval_checks(facts, expected_source_types=["knowledge_base"])

    assert result["kb_present"] is False


def test_source_diversity_counts_unique_source_types():
    """source_diversity must count distinct source_type values."""
    from eval.evaluators.retrieval_checks import compute_retrieval_checks

    facts = [
        {"score": 0.90, "source_type": "knowledge_base", "fact_age_days": 5},
        {"score": 0.80, "source_type": "website", "fact_age_days": 10},
        {"score": 0.70, "source_type": "knowledge_base", "fact_age_days": 3},
    ]
    result = compute_retrieval_checks(facts, expected_source_types=["knowledge_base"])

    assert result["source_diversity"] == 2


def test_staleness_is_max_fact_age():
    """staleness must equal the maximum fact_age_days across all facts."""
    from eval.evaluators.retrieval_checks import compute_retrieval_checks

    facts = [
        {"score": 0.90, "source_type": "knowledge_base", "fact_age_days": 5},
        {"score": 0.80, "source_type": "website", "fact_age_days": 45},
        {"score": 0.70, "source_type": "document", "fact_age_days": 12},
    ]
    result = compute_retrieval_checks(facts, expected_source_types=["knowledge_base"])

    assert result["staleness"] == 45


def test_retrieval_checks_with_empty_facts():
    """compute_retrieval_checks must handle empty facts list gracefully."""
    from eval.evaluators.retrieval_checks import compute_retrieval_checks

    result = compute_retrieval_checks([], expected_source_types=["knowledge_base"])

    assert result["retrieval_hit"] is False
    assert result["kb_present"] is False
    assert result["source_diversity"] == 0
    assert result["staleness"] == 0


# ─── Latency checks ────────────────────────────────────────────────────────────

def test_latency_checks_computes_total(monkeypatch):
    """compute_latency_checks must return total, retrieval, and generation latency."""
    from eval.evaluators.latency_checks import compute_latency_checks

    result = compute_latency_checks(
        total_ms=1500,
        retrieval_ms=400,
        generation_ms=1100,
    )

    assert result["total_latency_ms"] == 1500
    assert result["retrieval_latency_ms"] == 400
    assert result["generation_latency_ms"] == 1100


def test_latency_checks_accepts_zero_values():
    """compute_latency_checks must accept zero latency values without error."""
    from eval.evaluators.latency_checks import compute_latency_checks

    result = compute_latency_checks(total_ms=0, retrieval_ms=0, generation_ms=0)

    assert result["total_latency_ms"] == 0


# ─── Answer quality ────────────────────────────────────────────────────────────

def test_answer_quality_returns_three_dimensions(monkeypatch):
    """answer_quality judge must return accuracy, completeness, groundedness scores."""
    mock_response = MagicMock()
    mock_response.choices = [MagicMock()]
    mock_response.choices[0].message.content = (
        '{"accuracy": 0.9, "completeness": 0.8, "groundedness": 0.85}'
    )

    with patch("eval.evaluators.answer_quality.portkey_client") as mock_portkey:
        mock_portkey.chat.completions.create.return_value = mock_response
        from eval.evaluators.answer_quality import judge_answer_quality

        scores = judge_answer_quality(
            question="Do you offer payment plans?",
            answer="Yes, we offer 0% APR plans via CareCredit.",
            facts=[{"content": "We offer 0% APR payment plans."}],
        )

    assert "accuracy" in scores
    assert "completeness" in scores
    assert "groundedness" in scores
    assert 0.0 <= scores["accuracy"] <= 1.0
    assert 0.0 <= scores["completeness"] <= 1.0
    assert 0.0 <= scores["groundedness"] <= 1.0


def test_answer_quality_handles_invalid_json(monkeypatch):
    """judge_answer_quality must handle malformed LLM JSON output gracefully."""
    mock_response = MagicMock()
    mock_response.choices = [MagicMock()]
    mock_response.choices[0].message.content = "Sorry I cannot score this."

    with patch("eval.evaluators.answer_quality.portkey_client") as mock_portkey:
        mock_portkey.chat.completions.create.return_value = mock_response
        from eval.evaluators.answer_quality import judge_answer_quality

        scores = judge_answer_quality(
            question="test?",
            answer="test.",
            facts=[],
        )

    # On parse failure, should return neutral scores not crash
    assert scores["accuracy"] == 0.5
    assert scores["completeness"] == 0.5
    assert scores["groundedness"] == 0.5


def test_answer_quality_scores_clamped_to_unit_interval():
    """Scores outside [0,1] must be clamped."""
    mock_response = MagicMock()
    mock_response.choices = [MagicMock()]
    mock_response.choices[0].message.content = (
        '{"accuracy": 1.5, "completeness": -0.2, "groundedness": 0.9}'
    )

    with patch("eval.evaluators.answer_quality.portkey_client") as mock_portkey:
        mock_portkey.chat.completions.create.return_value = mock_response
        from eval.evaluators.answer_quality import judge_answer_quality

        scores = judge_answer_quality(question="q?", answer="a.", facts=[])

    assert scores["accuracy"] == 1.0
    assert scores["completeness"] == 0.0
    assert scores["groundedness"] == 0.9
