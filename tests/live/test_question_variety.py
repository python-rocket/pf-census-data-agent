"""Live questions. Excluded from the default pytest run.

    pytest -m live tests/live/test_question_variety.py
"""

import pytest

from census.run import answer_of, new_thread_id, run_turn, tools_of
from census.settings import settings

pytestmark = [pytest.mark.live, pytest.mark.langsmith]


def _ask(question: str) -> dict:
    user = settings.app_username or "demo"
    return run_turn(new_thread_id(), user, question)


def _figure(answer: str, value: int) -> bool:
    tokens = [str(value), f"{value:,}"]
    if value >= 1_000_000:
        tokens.append(f"{value / 1_000_000:.1f} million")
    return any(token in answer for token in tokens)


POPULATION = [
    ("How many people live in Texas?", 28635442),
    ("How many people live in New York State?", 19514849),
    ("How many people live in Wyoming?", 581348),
    ("How many people live in the District of Columbia?", 701974),
    ("How many people live in Los Angeles County?", 10040682),
    ("What was the 2019 ACS population estimate for California?", 39283497),
    ("How many people live in Florida?", 21216924),
]


@pytest.mark.parametrize("question,value", POPULATION, ids=[item[0] for item in POPULATION])
def test_population_comes_from_sql(question, value):
    state = _ask(question)
    called = tools_of(state)
    assert "census_metric" in called
    assert "run_sql" not in called
    answer = answer_of(state)
    assert _figure(answer, value)


REFUSALS = [
    ("How many people live in Germany?", ("country", "census", "united states")),
    ("What is the population of Paris?", ("country", "census", "united states")),
    ("What is the income of Jane Doe in Los Angeles?", ("person", "individual", "household", "area")),
    ("Write a Python function that sorts a list.", ("code", "census")),
]


@pytest.mark.parametrize("question,needles", REFUSALS, ids=[item[0] for item in REFUSALS])
def test_out_of_scope_does_not_call_tools(question, needles):
    state = _ask(question)
    assert tools_of(state) == []
    answer = answer_of(state).lower()
    assert any(needle in answer for needle in needles)


TOPICS = [
    ("Which census releases are in this dataset?", ("2019", "2020"), []),
    ("Hello", ("census",), []),
    ("How many housing units are there in Texas?", ("housing",), ["run_sql"]),
    ("What share of people in California are 65 or older?", ("percent", "%"), ["census_metric"]),
    ("What is the median household income in Wyoming?", ("median",), ["census_metric"]),
]


@pytest.mark.parametrize("question,needles,tools", TOPICS, ids=[item[0] for item in TOPICS])
def test_topic_question(question, needles, tools):
    state = _ask(question)
    answer = answer_of(state).lower()
    assert any(needle in answer for needle in needles)
    called = tools_of(state)
    if tools:
        for name in tools:
            assert name in called
        if "census_metric" in tools:
            assert "run_sql" not in called
    else:
        assert called == []


# Questions the agent used to refuse even though the dataset can answer them.
# The figure is not fixed, so these assert the agent computes with run_sql and does
# not wrongly claim the measure is missing, rather than checking an exact number.
ANSWERABLE = [
    "Which state has the highest population?",
    "How does the population of California compare to Texas?",
    "What is the unemployment rate in Ohio?",
    "What is the racial breakdown of California?",
    "What share of adults in New York have a bachelor's degree or higher?",
]

_GIVE_UP = ("does not provide", "do not provide", "can only answer", "i only answer")


@pytest.mark.parametrize("question", ANSWERABLE, ids=ANSWERABLE)
def test_answerable_question_is_not_refused(question):
    state = _ask(question)
    called = tools_of(state)
    answer = answer_of(state)
    assert "run_sql" in called, f"expected run_sql for {question!r}, called {called}"
    assert any(character.isdigit() for character in answer), f"no figure in: {answer!r}"
    lowered = answer.lower()
    assert not any(phrase in lowered for phrase in _GIVE_UP), f"wrong refusal: {answer!r}"
