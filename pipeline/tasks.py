"""Prefect tasks — atomic units of the eval pipeline."""

import subprocess
from datetime import date
from pathlib import Path

from prefect import task

from eval.runner import run_eval
from eval.root_cause import RootCause, run_root_cause_analysis
from ingest.langfuse_exporter import run_export

DBT_PROJECT_DIR = Path(__file__).parent.parent / "transform" / "quality_metrics"

DEMO_CLIENTS = [
    "demo-dental-001",
    "demo-legal-001",
]


@task(name="run_eval", retries=1)
def run_eval_task() -> dict:
    return run_eval(ci_mode=False)


@task(name="export_scores", retries=2)
def export_scores_task() -> int:
    return run_export()


@task(name="run_dbt")
def run_dbt_task() -> bool:
    result = subprocess.run(
        ["dbt", "run", "--profiles-dir", ".", "--project-dir", str(DBT_PROJECT_DIR)],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        print(f"dbt run failed:\n{result.stderr}")
        return False

    test_result = subprocess.run(
        ["dbt", "test", "--profiles-dir", ".", "--project-dir", str(DBT_PROJECT_DIR)],
        capture_output=True,
        text=True,
    )
    return test_result.returncode == 0


@task(name="root_cause_analysis")
def run_root_cause_task(target_date: date | None = None) -> list[RootCause]:
    target_date = target_date or date.today()
    results = []
    for client_id in DEMO_CLIENTS:
        try:
            rc = run_root_cause_analysis(client_id, target_date)
            results.append(rc)
        except Exception as exc:
            print(f"Root cause failed for {client_id}: {exc}")
    return results
