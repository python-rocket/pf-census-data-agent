import re
from pathlib import Path

from langchain.tools import tool

from census.settings import settings

_STOPWORDS = {
    "the", "and", "for", "what", "which", "how", "many", "much", "is", "are", "was", "of", "in", "a",
    "an", "to", "by", "do", "does", "there", "with", "who", "people", "state", "county", "states",
    "counties", "show", "give", "me", "tell", "about", "that", "this", "than", "per",
}


def _words(text: str) -> set[str]:
    """Lowercase words of three or more letters. A trailing s is dropped, so commutes finds commute."""
    words = set()
    for word in re.findall(r"[a-z]+", text.lower()):
        if len(word) < 3 or word in _STOPWORDS:
            continue
        words.add(word[:-1] if len(word) > 4 and word.endswith("s") else word)
    return words


def _header(text: str) -> tuple[str, str]:
    """The title and the 'Use for:' line. The body names many measures, so it is not matched."""
    lines = text.splitlines()
    use_for = next((line for line in lines if line.lower().startswith("use for:")), "")
    return (lines[0] if lines else ""), use_for


def rank_playbooks(question: str, files: list[Path]) -> list[tuple[int, Path, str]]:
    """Playbooks with at least one question word in their header, best first. A title word counts twice."""
    asked = _words(question)
    ranked = []
    for path in files:
        text = path.read_text(encoding="utf-8")
        title, use_for = _header(text)
        score = 2 * len(asked & _words(title)) + len(asked & _words(use_for))
        if score:
            ranked.append((score, path, text))
    ranked.sort(key=lambda item: (-item[0], item[1].name))
    return ranked


@tool
def search_playbooks(question: str) -> str:
    """Search worked examples of how to answer a census question. Use this when the calculation or the variable is not already in the instructions. Pass the topic words, such as "median rent" or "income by race"."""
    folder = settings.knowledge_dir / "playbooks"
    files = sorted(path for path in folder.glob("*.md") if path.is_file())
    if not files:
        return "No playbooks have been written yet. Use variables_in_table or search_variables, then run_sql."
    ranked = rank_playbooks(question, files)
    if not ranked:
        titles = "; ".join(path.read_text(encoding="utf-8").splitlines()[0].lstrip("# ") for path in files)
        return (
            "No playbook matched. Do not search playbooks again for this question. "
            f"Use the census table list and variables_in_table. Playbooks cover: {titles}"
        )
    best = [item for item in ranked[:2] if item[0] == ranked[0][0]]
    return "\n\n".join(f"# {path.name}\n{text.strip()}" for _, path, text in best)
