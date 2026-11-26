import pytest

from census.settings import settings
from census.tools.playbooks import rank_playbooks, search_playbooks

FILES = sorted((settings.knowledge_dir / "playbooks").glob("*.md"))


@pytest.mark.parametrize(
    "question,expected",
    [
        ("median rent in Travis County", "medians_and_averages.md"),
        ("average household income", "medians_and_averages.md"),
        ("household income by race in California", "income_by_race_and_sex.md"),
        (
            "income by race household income California mean aggregate coverage households",
            "income_by_race_and_sex.md",
        ),
        ("gender pay gap in Michigan", "income_by_race_and_sex.md"),
        ("How many people speak Spanish at home in Miami-Dade?", "language_at_home.md"),
        ("How do people commute to work?", "commuting.md"),
        ("poverty rate in Mississippi", "poverty_rate.md"),
        ("which state has the largest population", "state_population_ranking.md"),
    ],
)
def test_the_matching_playbook_ranks_first(question, expected):
    assert rank_playbooks(question, FILES)[0][1].name == expected


def test_every_playbook_has_a_use_for_line():
    for path in FILES:
        assert "\nUse for: " in path.read_text(encoding="utf-8"), path.name


def test_an_unrelated_question_matches_no_playbook():
    text = search_playbooks.func("How many veterans live in Florida?")
    assert text.startswith("No playbook matched")
