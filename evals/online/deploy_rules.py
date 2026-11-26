"""Deploy code rules from evals/online/rules. They score new traces on the LangSmith server.

    python -m evals.online.deploy_rules all
    python -m evals.online.deploy_rules called_tool --on-exists replace

Each file is one rule and must define perform_eval(run). It may set PROJECT, FILTER,
and SAMPLING_RATE. The whole file is uploaded, so it must not import project code.
"""

import json
from pathlib import Path

from langsmith import Client

from evals._langsmith import clear_rule, files_in, load_module, pick, project_session, rule_body, selection_args

RULES_DIR = Path(__file__).parent / "rules"


def sync_rule(client: Client, name: str, path: Path, on_exists: str) -> None:
    module = load_module(path, required=("perform_eval",))
    session = project_session(client, module)
    action = clear_rule(client, str(session.id), name, on_exists)
    if action is None:
        return
    body = rule_body(
        module,
        name,
        str(session.id),
        code_evaluators=[{"code": path.read_text(), "language": "python"}],
    )
    client.request_with_retries("POST", "/runs/rules", data=json.dumps(body))
    print(f"{action} {name} on {session.name}")


def main() -> None:
    args = selection_args("Deploy LangSmith code rules from evals/online/rules.", "Rule")
    client = Client()
    for name, path in pick(files_in(RULES_DIR, ".py"), args.name).items():
        sync_rule(client, name, path, args.on_exists)


if __name__ == "__main__":
    main()
