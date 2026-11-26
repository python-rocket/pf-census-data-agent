"""Save one LangSmith experiment to evals/results, so runs can be compared in git.

    python -m evals.export_experiment census-default-8a659077

The file is named after the experiment start date and the experiment name. It holds the
average of each score, the latency, and every case with its tools, answer, and scores.
"""

import argparse
import json
from collections import defaultdict
from pathlib import Path

from langsmith import Client

import census.settings  # noqa: F401  loads .env

RESULTS_DIR = Path(__file__).parent / "results"


def seconds(run) -> float | None:
    if run.start_time and run.end_time:
        return round((run.end_time - run.start_time).total_seconds(), 1)
    return None


def percentile(values: list[float], share: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(share * len(ordered)))]


def export(client: Client, name: str) -> Path:
    project = client.read_project(project_name=name)
    runs = list(client.list_runs(project_name=name, is_root=True))
    scores: dict[str, dict[str, float]] = defaultdict(dict)
    for feedback in client.list_feedback(run_ids=[run.id for run in runs]):
        if feedback.score is not None:
            scores[str(feedback.run_id)][feedback.key] = float(feedback.score)

    cases = []
    for run in sorted(runs, key=lambda item: item.start_time):
        outputs = run.outputs or {}
        cases.append(
            {
                "question": (run.inputs or {}).get("inputs", run.inputs or {}).get("question"),
                "tools": outputs.get("tools"),
                "answer": outputs.get("answer"),
                "seconds": seconds(run),
                "error": run.error,
                "scores": scores.get(str(run.id), {}),
            }
        )

    by_key: dict[str, list[float]] = defaultdict(list)
    for case in cases:
        for key, value in case["scores"].items():
            by_key[key].append(value)
    latencies = [case["seconds"] for case in cases if case["seconds"] is not None]
    metadata = (project.extra or {}).get("metadata", {})

    result = {
        "experiment": name,
        "started_at": project.start_time.isoformat(),
        "dataset": metadata.get("dataset_version"),
        "model": metadata.get("model"),
        "judge": metadata.get("judge"),
        "git_commit": (metadata.get("git") or {}).get("commit"),
        "git_dirty": (metadata.get("git") or {}).get("dirty"),
        "cases": len(cases),
        "scores": {key: round(sum(values) / len(values), 3) for key, values in sorted(by_key.items())},
        "seconds_p50": percentile(latencies, 0.5),
        "seconds_p95": percentile(latencies, 0.95),
        "seconds_max": max(latencies) if latencies else None,
        "failed": [
            {"question": case["question"], "failed": sorted(k for k, v in case["scores"].items() if v < 1)}
            for case in cases
            if any(value < 1 for value in case["scores"].values())
        ],
        "runs": cases,
    }

    RESULTS_DIR.mkdir(exist_ok=True)
    path = RESULTS_DIR / f"{project.start_time:%Y-%m-%d}_{name}.json"
    path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def main() -> None:
    parser = argparse.ArgumentParser(description="Save one LangSmith experiment to evals/results.")
    parser.add_argument("experiment", help="Experiment name, such as census-default-8a659077")
    args = parser.parse_args()
    print(export(Client(), args.experiment))


if __name__ == "__main__":
    main()
