"""Replay the census dataset against the running agent server and score each answer.

Push the dataset once, start the server, then run the experiment:

    python -m evals.sync_datasets census_cases
    langgraph dev --port 2026
    python -m evals.experiments.census_cases
    python -m evals.experiments.census_cases --no-judge

The local chat does not need this server. It runs the same graph in-process.
"""

import argparse

from langgraph_sdk import get_sync_client
from langsmith import Client

from census.lib.messages import last_ai_text, tool_call_names
from census.settings import settings
from evals.evaluators import CODE_EVALUATORS, correctness_judge


def as_state(result) -> dict:
    if isinstance(result, dict):
        error = result.get("__error__")
        if error:
            message = error.get("message") if isinstance(error, dict) else str(error)
            raise RuntimeError(message)
        return result
    if isinstance(result, list):
        for item in reversed(result):
            if isinstance(item, dict):
                return as_state(item)
    return {}


def make_target(model: str | None):
    server = get_sync_client(url=settings.server_url)

    def target(inputs: dict) -> dict:
        thread = server.threads.create()
        context = {"user_id": inputs.get("user_id", settings.app_username or "demo")}
        if model:
            context["model"] = model
        state = as_state(
            server.runs.wait(
                thread["thread_id"],
                "census",
                input={"messages": [{"role": "user", "content": inputs["question"]}]},
                context=context,
            )
        )
        messages = state.get("messages") or []
        return {
            "tools": tool_call_names(messages),
            "answer": last_ai_text(messages),
            "paused": bool(state.get("__interrupt__")),
        }

    return target


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the census LangSmith experiment against the agent server.")
    parser.add_argument("--dataset", default="census_cases")
    parser.add_argument("--model", help="Sets context.model for every run.")
    parser.add_argument(
        "--no-judge",
        action="store_true",
        help="Score with the Python checks only. By default an LLM judge also scores each answer against expected.",
    )
    args = parser.parse_args()

    evaluators = list(CODE_EVALUATORS)
    if not args.no_judge:
        evaluators.append(correctness_judge())
    prefix = f"census-{args.model or 'default'}".replace(":", "-").replace("/", "-")

    Client().evaluate(
        make_target(args.model),
        data=args.dataset,
        evaluators=evaluators,
        experiment_prefix=prefix,
        metadata={"graph": "census", "model": args.model or "default", "judge": not args.no_judge},
        max_concurrency=1,
    )


if __name__ == "__main__":
    main()
