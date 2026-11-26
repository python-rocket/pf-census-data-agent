"""Create LangSmith datasets from the JSON files in evals/datasets.

    python -m evals.sync_datasets all
    python -m evals.sync_datasets coach_cases --on-exists replace

The file name is the dataset name. A file is a list of examples, or an object with
"description" and "examples". Replace deletes the dataset and creates it again from the file.
"""

import json
from pathlib import Path

from langsmith import Client

from evals._langsmith import files_in, pick, selection_args

DATASETS_DIR = Path(__file__).parent / "datasets"


def load_dataset(path: Path) -> tuple[str | None, list[dict]]:
    data = json.loads(path.read_text())
    if isinstance(data, list):
        return None, data
    if isinstance(data, dict):
        return data.get("description"), data["examples"]
    raise ValueError(f"{path.name} must be a list of examples or an object with an examples field")


def sync_dataset(client: Client, name: str, path: Path, on_exists: str) -> None:
    description, examples = load_dataset(path)
    if client.has_dataset(dataset_name=name):
        if on_exists == "ignore":
            print(f"ignore {name}: already exists")
            return
        client.delete_dataset(dataset_name=name)
        action = "replaced"
    else:
        action = "created"
    dataset = client.create_dataset(dataset_name=name, description=description)
    if examples:
        client.create_examples(dataset_id=dataset.id, examples=examples)
    print(f"{action} {name} ({len(examples)} examples)")


def main() -> None:
    args = selection_args("Create LangSmith datasets from evals/datasets.", "Dataset")
    client = Client()
    for name, path in pick(files_in(DATASETS_DIR, ".json"), args.name).items():
        sync_dataset(client, name, path, args.on_exists)


if __name__ == "__main__":
    main()
