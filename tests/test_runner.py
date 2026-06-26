"""Tests for the eval runner (TDD)."""

import json
import pytest
from unittest.mock import patch, MagicMock, call
from pathlib import Path


MOCK_INTERACT_RESPONSE = {
    "answer": "Yes, we offer payment plans via CareCredit.",
    "sources": [
        {
            "content": "We offer 0% APR payment plans.",
            "source_type": "knowledge_base",
            "score": 0.92,
            "fact_age_days": 5,
        }
    ],
    "trace_id": "trace-abc-123",
    "latency_ms": 850.0,
}


def test_load_dataset_returns_list(tmp_path):
    """load_dataset must parse JSON file and return a list of Q&A items."""
    data = [{"input": "test?", "metadata": {"question_category": "general"}}]
    seeds_dir = tmp_path / "seeds" / "datasets"
    seeds_dir.mkdir(parents=True)
    (seeds_dir / "test_dataset.json").write_text(json.dumps(data))

    with patch("eval.runner.SEEDS_DIR", seeds_dir):
        from eval.runner import load_dataset
        result = load_dataset("test_dataset")

    assert isinstance(result, list)
    assert len(result) == 1
    assert result[0]["input"] == "test?"


def test_submit_scores_calls_create_score():
    """submit_scores must call create_score for each dimension."""
    with patch("eval.runner._langfuse_client") as mock_lf:
        from eval.runner import submit_scores, _langfuse_client

    mock_lf_instance = MagicMock()

    with patch("eval.runner._get_langfuse", return_value=mock_lf_instance):
        from eval.runner import submit_scores

        submit_scores(
            trace_id="trace-001",
            quality_scores={"accuracy": 0.9, "groundedness": 0.85, "completeness": 0.8},
            retrieval_scores={"retrieval_hit": True, "kb_present": False},
            latency_scores={"total_latency_ms": 900.0},
        )

    assert mock_lf_instance.create_score.call_count == 6


def test_submit_scores_converts_bool_to_float():
    """Boolean scores must be converted to 1.0/0.0 before submission."""
    calls_received = []

    def capture(*args, **kwargs):
        calls_received.append(kwargs)

    mock_lf = MagicMock()
    mock_lf.create_score.side_effect = capture

    with patch("eval.runner._get_langfuse", return_value=mock_lf):
        from eval.runner import submit_scores

        submit_scores(
            trace_id="trace-001",
            quality_scores={},
            retrieval_scores={"retrieval_hit": True, "kb_present": False},
            latency_scores={},
        )

    values = {c["name"]: c["value"] for c in calls_received}
    assert values["retrieval_hit"] == 1.0
    assert values["kb_present"] == 0.0


def test_run_single_interaction_calls_agent():
    """run_single_interaction must POST to the mock agent URL."""
    import httpx
    mock_response = MagicMock()
    mock_response.raise_for_status = MagicMock()
    mock_response.json.return_value = MOCK_INTERACT_RESPONSE

    with patch("eval.runner.httpx.post", return_value=mock_response) as mock_post:
        from eval.runner import run_single_interaction

        result = run_single_interaction("client-001", "test?", "dental", "pricing")

    assert mock_post.called
    assert result["answer"] == MOCK_INTERACT_RESPONSE["answer"]
    assert result["trace_id"] == "trace-abc-123"


def test_run_eval_returns_summary():
    """run_eval must return a dict with mean_accuracy, mean_groundedness, kb_present_rate."""
    mock_quality = {"accuracy": 0.9, "completeness": 0.85, "groundedness": 0.88}
    mock_retrieval = {"retrieval_hit": True, "kb_present": True, "source_diversity": 1, "staleness": 5}
    mock_latency = {"total_latency_ms": 800.0, "retrieval_latency_ms": 240.0, "generation_latency_ms": 560.0}

    mock_response = MagicMock()
    mock_response.raise_for_status = MagicMock()
    mock_response.json.return_value = MOCK_INTERACT_RESPONSE

    with patch("eval.runner.httpx.post", return_value=mock_response), \
         patch("eval.runner.judge_answer_quality", return_value=mock_quality), \
         patch("eval.runner.compute_retrieval_checks", return_value=mock_retrieval), \
         patch("eval.runner.compute_latency_checks", return_value=mock_latency), \
         patch("eval.runner._get_langfuse") as mock_get_lf:

        mock_lf = MagicMock()
        mock_get_lf.return_value = mock_lf

        from eval.runner import run_eval, DEMO_CLIENTS, load_dataset

        # Use a minimal dataset to speed up the test
        with patch("eval.runner.load_dataset", return_value=[
            {"input": "test?", "metadata": {"question_category": "pricing", "expected_source_types": ["knowledge_base"]}}
        ]):
            summary = run_eval(ci_mode=False)

    assert "mean_accuracy" in summary
    assert "mean_groundedness" in summary
    assert "kb_present_rate" in summary
    assert "total_questions" in summary
    assert summary["mean_accuracy"] == pytest.approx(0.9)


def test_run_eval_ci_mode_passes_good_scores():
    """run_eval with ci_mode=True must not sys.exit when scores are above thresholds."""
    mock_quality = {"accuracy": 0.95, "completeness": 0.90, "groundedness": 0.92}
    mock_retrieval = {"retrieval_hit": True, "kb_present": True, "source_diversity": 2, "staleness": 3}
    mock_latency = {"total_latency_ms": 500.0, "retrieval_latency_ms": 150.0, "generation_latency_ms": 350.0}

    mock_response = MagicMock()
    mock_response.raise_for_status = MagicMock()
    mock_response.json.return_value = MOCK_INTERACT_RESPONSE

    with patch("eval.runner.httpx.post", return_value=mock_response), \
         patch("eval.runner.judge_answer_quality", return_value=mock_quality), \
         patch("eval.runner.compute_retrieval_checks", return_value=mock_retrieval), \
         patch("eval.runner.compute_latency_checks", return_value=mock_latency), \
         patch("eval.runner._get_langfuse") as mock_get_lf, \
         patch("eval.runner.load_dataset", return_value=[
             {"input": "q?", "metadata": {"question_category": "pricing", "expected_source_types": ["knowledge_base"]}}
         ]):

        mock_get_lf.return_value = MagicMock()
        from eval.runner import run_eval

        # Should NOT raise SystemExit
        summary = run_eval(ci_mode=True)

    assert summary["mean_accuracy"] >= 0.80


def test_run_eval_ci_mode_fails_bad_scores():
    """run_eval with ci_mode=True must sys.exit(1) when scores are below thresholds."""
    mock_quality = {"accuracy": 0.60, "completeness": 0.50, "groundedness": 0.55}
    mock_retrieval = {"retrieval_hit": False, "kb_present": False, "source_diversity": 0, "staleness": 60}
    mock_latency = {"total_latency_ms": 5000.0, "retrieval_latency_ms": 1000.0, "generation_latency_ms": 4000.0}

    mock_response = MagicMock()
    mock_response.raise_for_status = MagicMock()
    mock_response.json.return_value = MOCK_INTERACT_RESPONSE

    with patch("eval.runner.httpx.post", return_value=mock_response), \
         patch("eval.runner.judge_answer_quality", return_value=mock_quality), \
         patch("eval.runner.compute_retrieval_checks", return_value=mock_retrieval), \
         patch("eval.runner.compute_latency_checks", return_value=mock_latency), \
         patch("eval.runner._get_langfuse") as mock_get_lf, \
         patch("eval.runner.load_dataset", return_value=[
             {"input": "q?", "metadata": {"question_category": "pricing", "expected_source_types": ["knowledge_base"]}}
         ]):

        mock_get_lf.return_value = MagicMock()
        from eval.runner import run_eval

        with pytest.raises(SystemExit) as exc_info:
            run_eval(ci_mode=True)

    assert exc_info.value.code == 1
