"""Deploy LLM-as-judge rules from evals/online/judges.

    python -m evals.online.deploy_judges all
    python -m evals.online.deploy_judges answer_good --on-exists replace

Each file is one judge and sets PROMPT, SCHEMA, and MODEL. It may set PROJECT, FILTER,
and SAMPLING_RATE. The prompt is saved in LangSmith, then a rule turns the judge on for
that tracing project.
"""

import asyncio
import json
from pathlib import Path

from langchain_core.prompts.structured import StructuredPrompt
from langchain_core.runnables import RunnableSequence
from langchain_openai import ChatOpenAI
from langsmith import Client
from langsmith.utils import LangSmithConflictError

from evals._langsmith import clear_rule, files_in, load_module, pick, project_session, rule_body, selection_args

JUDGES_DIR = Path(__file__).parent / "judges"


def ensure_evaluator(client: Client, name: str, handle: str) -> str:
    async def find_or_create() -> str:
        async for evaluator in await client.evaluators.list(name_contains=name):
            if evaluator.name == name and evaluator.type == "llm":
                return evaluator.id
        created = await client.evaluators.create(
            name=name,
            type="llm",
            llm_evaluator={
                "prompt_repo_handle": handle,
                "commit_hash_or_tag": "latest",
                "variable_mapping": {"input": "input", "output": "output"},
            },
        )
        return created.evaluator.id

    return asyncio.run(find_or_create())


def sync_judge(client: Client, name: str, path: Path, on_exists: str) -> None:
    module = load_module(path, required=("PROMPT", "SCHEMA", "MODEL"))
    session = project_session(client, module)
    action = clear_rule(client, str(session.id), name, on_exists)
    if action is None:
        return

    prompt = StructuredPrompt([("human", module.PROMPT)], schema_=module.SCHEMA, template_format="mustache")
    try:
        client.push_prompt(
            name,
            # No temperature. gpt-6-sol reasons by default, and that mode rejects temperature.
            object=RunnableSequence(first=prompt, last=ChatOpenAI(model=module.MODEL)),
            description=f"LLM judge {name}",
        )
    except LangSmithConflictError:
        pass
    evaluator_id = ensure_evaluator(client, name, client.get_prompt(name).repo_handle)

    body = rule_body(module, name, str(session.id), evaluator_id=evaluator_id)
    client.request_with_retries("POST", "/runs/rules", data=json.dumps(body))
    print(f"{action} {name} on {session.name}")


def main() -> None:
    args = selection_args("Deploy LangSmith LLM judges from evals/online/judges.", "Judge")
    client = Client()
    for name, path in pick(files_in(JUDGES_DIR, ".py"), args.name).items():
        sync_judge(client, name, path, args.on_exists)


if __name__ == "__main__":
    main()
