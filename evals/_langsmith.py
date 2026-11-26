"""Shared by the scripts that push datasets, rules, and judges to LangSmith."""

import argparse
import importlib.util
import os
from pathlib import Path

from langsmith import Client

import census.settings  # noqa: F401  loads .env


def files_in(folder: Path, suffix: str) -> dict[str, Path]:
    """File stem to path, skipping files that start with an underscore."""
    return {p.stem: p for p in sorted(folder.glob(f"*{suffix}")) if not p.name.startswith("_")}


def selection_args(description: str, what: str) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("name", help=f'{what} file name without extension, or "all"')
    parser.add_argument(
        "--on-exists",
        choices=("ignore", "replace"),
        default="ignore",
        help="What to do when it already exists. Default: ignore.",
    )
    return parser.parse_args()


def pick(available: dict[str, Path], name: str) -> dict[str, Path]:
    if not available:
        raise SystemExit("Nothing to deploy in this folder.")
    if name == "all":
        return available
    if name in available:
        return {name: available[name]}
    raise SystemExit(f"Unknown {name!r}. Available: {', '.join(available)}")


def load_module(path: Path, required: tuple[str, ...]):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    if spec is None or spec.loader is None:
        raise ValueError(f"Cannot load {path.name}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    for field in required:
        if not getattr(module, field, None):
            raise ValueError(f"{path.name} must define {field}")
    return module


def project_session(client: Client, module):
    """The tracing project a rule is attached to: PROJECT in the file, else LANGSMITH_PROJECT."""
    name = getattr(module, "PROJECT", None) or os.environ.get("LANGSMITH_PROJECT")
    if not name:
        raise ValueError("Set PROJECT in the file, or LANGSMITH_PROJECT in .env")
    return client.read_project(project_name=name)


def clear_rule(client: Client, session_id: str, name: str, on_exists: str) -> str | None:
    """Delete rules with this display name. Returns the action, or None when an existing rule is kept."""
    response = client.request_with_retries("GET", "/runs/rules", params={"session_id": session_id})
    data = response.json()
    rules = data if isinstance(data, list) else list(data.get("items") or data.get("rules") or [])
    existing = [rule for rule in rules if rule.get("display_name") == name]
    if existing and on_exists == "ignore":
        print(f"ignore {name}: already exists")
        return None
    for rule in existing:
        client.request_with_retries("DELETE", f"/runs/rules/{rule['id']}")
    return "replaced" if existing else "created"


def rule_body(module, name: str, session_id: str, **fields) -> dict:
    body = {
        "display_name": name,
        "session_id": session_id,
        "sampling_rate": getattr(module, "SAMPLING_RATE", 1),
        "is_enabled": True,
        **fields,
    }
    rule_filter = getattr(module, "FILTER", None)
    if rule_filter:
        body["filter"] = rule_filter
    return body
