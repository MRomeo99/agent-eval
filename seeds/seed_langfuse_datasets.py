"""Seed Langfuse datasets from JSON files. Idempotent — creates or updates."""

import json
import os
from pathlib import Path

from dotenv import load_dotenv
from langfuse import Langfuse

load_dotenv()

DATASETS_DIR = Path(__file__).parent / "datasets"
DATASET_CONFIGS = [
    ("industry_qa_dental", "industry_qa_dental.json"),
    ("industry_qa_legal", "industry_qa_legal.json"),
]


def seed_dataset(client: Langfuse, dataset_name: str, items: list[dict]) -> None:
    try:
        client.get_dataset(dataset_name)
        print(f"Dataset '{dataset_name}' already exists — updating items.")
    except Exception:
        client.create_dataset(
            name=dataset_name,
            description=f"Ground-truth Q&A pairs for {dataset_name.replace('_', ' ')} eval",
        )
        print(f"Created dataset '{dataset_name}'.")

    for i, item in enumerate(items):
        client.create_dataset_item(
            dataset_name=dataset_name,
            input=item["input"],
            metadata=item.get("metadata", {}),
        )

    print(f"  Seeded {len(items)} items into '{dataset_name}'.")


def main() -> None:
    client = Langfuse(
        public_key=os.environ["LANGFUSE_PUBLIC_KEY"],
        secret_key=os.environ["LANGFUSE_SECRET_KEY"],
        host=os.environ.get("LANGFUSE_BASE_URL", "http://localhost:3000"),
    )

    for dataset_name, filename in DATASET_CONFIGS:
        path = DATASETS_DIR / filename
        items = json.loads(path.read_text())
        seed_dataset(client, dataset_name, items)

    print("Done seeding all datasets.")


if __name__ == "__main__":
    main()
