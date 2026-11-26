from collections.abc import Callable
from functools import cache
from pathlib import Path


def prompt_loader(folder: Path) -> Callable[[str], str]:
    """Return load(name), which reads <folder>/<name>.md."""

    @cache
    def load(name: str) -> str:
        return (folder / f"{name}.md").read_text(encoding="utf-8").strip()

    return load
