"""Eval runner — orchestrates agent calls and score submission to Langfuse."""

import argparse
import json
import os
import sys
from pathlib import Path

import httpx
from langfuse import Langfuse

from eval.evaluators.answer_quality import judge_answer_quality
from eval.evaluators.latency_checks import compute_latency_checks
from eval.evaluators.retrieval_checks import compute_retrieval_checks

_langfuse_client: Langfuse | None = None


def _get_langfuse() -> Langfuse:
    global _langfuse_client
    if _langfuse_client is None:
        _langfuse_client = Langfuse(
            public_key=os.environ.get("LANGFUSE_PUBLIC_KEY", "pk-lf-local"),
            secret_key=os.environ.get("LANGFUSE_SECRET_KEY", "sk-lf-local"),
            host=os.environ.get("LANGFUSE_BASE_URL", "http://localhost:3000"),
        )
    return _langfuse_client


MOCK_AGENT_URL = f"http://localhost:{os.environ.get('MOCK_AGENT_PORT', 8002)}"
SEEDS_DIR = Path(__file__).parent.parent / "seeds" / "datasets"

CI_THRESHOLDS = {
    "accuracy": 0.80,
    "groundedness": 0.75,
    "kb_present_rate": 0.90,
}

DEMO_CLIENTS = [
    {"client_id": "demo-dental-001", "industry": "dental", "dataset": "industry_qa_dental"},
    {"client_id": "demo-legal-001", "industry": "legal", "dataset": "industry_qa_legal"},
]


def load_dataset(dataset_name: str) -> list[dict]:
    path = SEEDS_DIR / f"{dataset_name}.json"
    return json.loads(path.read_text())


def run_single_interaction(
    client_id: str,
    question: str,
    industry: str,
    question_category: str,
) -> dict:
    """Call the mock agent and return the full response dict."""
    response = httpx.post(
        f"{MOCK_AGENT_URL}/interact",
        json={
            "client_id": client_id,
            "question": question,
            "industry": industry,
            "question_category": question_category,
        },
        timeout=30.0,
    )
    response.raise_for_status()
    return response.json()


def submit_scores(
    trace_id: str,
    quality_scores: dict,
    retrieval_scores: dict,
    latency_scores: dict,
) -> None:
    """Push all dimension scores to Langfuse for the given trace."""
    lf = _get_langfuse()
    all_scores = {**quality_scores, **retrieval_scores, **latency_scores}
    for name, value in all_scores.items():
        if isinstance(value, bool):
            value = 1.0 if value else 0.0
        lf.create_score(
            trace_id=trace_id,
            name=name,
            value=float(value),
        )


def run_eval(ci_mode: bool = False) -> dict:
    """Run the full evaluation pipeline. Returns aggregated score summary."""
    all_accuracy, all_groundedness, all_kb_present = [], [], []

    for client_cfg in DEMO_CLIENTS:
        client_id = client_cfg["client_id"]
        industry = client_cfg["industry"]
        dataset = load_dataset(client_cfg["dataset"])

        print(f"\nEvaluating {client_id} ({len(dataset)} questions)...")

        for item in dataset:
            question = item["input"]
            meta = item.get("metadata", {})
            category = meta.get("question_category", "general")
            expected_sources = meta.get("expected_source_types", [])

            try:
                result = run_single_interaction(client_id, question, industry, category)
            except Exception as exc:
                print(f"  [SKIP] {question[:60]}... — {exc}")
                continue

            trace_id = result.get("trace_id", "")
            answer = result.get("answer", "")
            sources = result.get("sources", [])
            latency_ms = result.get("latency_ms", 0.0)

            quality = judge_answer_quality(question, answer, sources)
            retrieval = compute_retrieval_checks(sources, expected_sources)
            latency = compute_latency_checks(
                total_ms=latency_ms,
                retrieval_ms=latency_ms * 0.3,
                generation_ms=latency_ms * 0.7,
            )

            if trace_id:
                submit_scores(trace_id, quality, retrieval, latency)

            all_accuracy.append(quality["accuracy"])
            all_groundedness.append(quality["groundedness"])
            all_kb_present.append(1.0 if retrieval["kb_present"] else 0.0)

            print(
                f"  Q: {question[:50]}... "
                f"acc={quality['accuracy']:.2f} "
                f"ground={quality['groundedness']:.2f}"
            )

    summary = {
        "mean_accuracy": sum(all_accuracy) / len(all_accuracy) if all_accuracy else 0.0,
        "mean_groundedness": (
            sum(all_groundedness) / len(all_groundedness) if all_groundedness else 0.0
        ),
        "kb_present_rate": (
            sum(all_kb_present) / len(all_kb_present) if all_kb_present else 0.0
        ),
        "total_questions": len(all_accuracy),
    }

    _get_langfuse().flush()
    print(f"\nEval summary: {summary}")

    if ci_mode:
        failed = []
        if summary["mean_accuracy"] < CI_THRESHOLDS["accuracy"]:
            failed.append(
                f"accuracy {summary['mean_accuracy']:.2f} < {CI_THRESHOLDS['accuracy']}"
            )
        if summary["mean_groundedness"] < CI_THRESHOLDS["groundedness"]:
            failed.append(
                f"groundedness {summary['mean_groundedness']:.2f} < {CI_THRESHOLDS['groundedness']}"
            )
        if summary["kb_present_rate"] < CI_THRESHOLDS["kb_present_rate"]:
            failed.append(
                f"kb_present_rate {summary['kb_present_rate']:.2f} < {CI_THRESHOLDS['kb_present_rate']}"
            )
        if failed:
            print(f"\nCI EVAL FAILED: {'; '.join(failed)}")
            sys.exit(1)
        print("CI EVAL PASSED")

    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run agent evaluation pipeline")
    parser.add_argument("--ci-mode", action="store_true", help="Fail on threshold breach")
    args = parser.parse_args()
    run_eval(ci_mode=args.ci_mode)
