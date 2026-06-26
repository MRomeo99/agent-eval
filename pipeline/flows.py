"""Prefect flows for the agent eval platform daily pipeline."""

import os
from datetime import date

from prefect import flow

from pipeline.tasks import (
    run_eval_task,
    export_scores_task,
    run_dbt_task,
    run_root_cause_task,
)


@flow(name="run_daily_eval", log_prints=True)
def run_daily_eval(target_date: date | None = None) -> dict:
    """Full daily eval pipeline: eval → export → transform → root cause."""
    target_date = target_date or date.today()
    print(f"Starting daily eval pipeline for {target_date}")

    eval_summary = run_eval_task()
    print(f"Eval complete: {eval_summary}")

    export_count = export_scores_task()
    print(f"Exported {export_count} scores to DuckDB.")

    dbt_ok = run_dbt_task()
    print(f"dbt transform: {'ok' if dbt_ok else 'FAILED'}")

    root_causes = run_root_cause_task(target_date=target_date)
    print(f"Root cause analysis complete for {len(root_causes)} clients.")

    return {
        "date": str(target_date),
        "eval_summary": eval_summary,
        "scores_exported": export_count,
        "dbt_ok": dbt_ok,
        "root_causes": [r.__dict__ for r in root_causes],
    }


@flow(name="export_langfuse_scores", log_prints=True)
def export_langfuse_scores() -> int:
    return export_scores_task()


@flow(name="run_dbt_quality_models", log_prints=True)
def run_dbt_quality_models() -> bool:
    return run_dbt_task()
