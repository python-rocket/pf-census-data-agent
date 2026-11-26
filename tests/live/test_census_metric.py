"""The prepared-measure tool is the path taken for the semantic view.

    pytest -m live tests/live/test_census_metric.py
"""

import pytest

from census.run import answer_of, new_thread_id, run_turn, tools_of
from census.settings import settings

pytestmark = [pytest.mark.live, pytest.mark.langsmith]


def _ask(question: str) -> dict:
    user = settings.app_username or "demo"
    return run_turn(new_thread_id(), user, question)


CASES = [
    (
        "How many people live in California?",
        "census_metric",
        ("39346023", "39,346,023", "39.3"),
    ),
    (
        "What share of people in California are 65 or older?",
        "census_metric",
        ("percent", "%"),
    ),
    (
        "What is the median household income in Wyoming?",
        "census_metric",
        ("median",),
    ),
    (
        "How many housing units are there in Texas?",
        "run_sql",
        ("housing",),
    ),
]


@pytest.mark.parametrize("question,tool,needles", CASES, ids=[item[0] for item in CASES])
def test_prepared_measure_uses_the_semantic_tool(question, tool, needles):
    state = _ask(question)
    called = tools_of(state)
    assert tool in called
    if tool == "census_metric":
        assert "run_sql" not in called
    else:
        assert "census_metric" not in called
    answer = answer_of(state).lower()
    assert any(needle.lower() in answer for needle in needles)
