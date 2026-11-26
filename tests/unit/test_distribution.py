import pytest

from census.tools.catalog import CensusTable
from census.tools.distribution import (
    Bracket,
    bracket_sets,
    interpolated_median,
    median_for_prefix,
    parse_bracket,
)


@pytest.mark.parametrize(
    "label,bounds",
    [
        ("Less than $10 000", (0, 10000)),
        ("$10 000 to $14 999", (10000, 15000)),
        ("$200 000 or more", (200000, None)),
        ("$1 000 000 to $1 499 999", (1000000, 1500000)),
        ("$1 to $2 499 or loss", (1, 2500)),
        ("Less than 5 minutes", (0, 5)),
        ("90 or more minutes", (90, None)),
        ("Under 5 years", (0, 5)),
        ("18 and 19 years", (18, 20)),
        ("20 years", (20, 21)),
        ("85 years and over", (85, None)),
    ],
)
def test_bracket_labels_parse(label, bounds):
    assert parse_bracket(label) == bounds


@pytest.mark.parametrize("label", ["Total", "Male", "No cash rent", "With cash rent", "1.00 to 1.24"])
def test_other_labels_are_not_brackets(label):
    assert parse_bracket(label) is None


def _brackets(*bounds):
    return [Bracket(f"X{i}", "", low, high) for i, (low, high) in enumerate(bounds)]


def test_median_interpolates_inside_the_middle_bracket():
    brackets = _brackets((0, 10), (10, 20), (20, None))
    median, bracket = interpolated_median(list(zip(brackets, [20, 40, 40])))
    assert bracket.low == 10
    assert median == pytest.approx(17.5)


def test_median_in_the_open_top_bracket_is_its_lower_bound():
    brackets = _brackets((0, 10), (10, None))
    median, bracket = interpolated_median(list(zip(brackets, [10, 90])))
    assert bracket.high is None
    assert median == 10


def test_an_empty_place_has_no_median():
    with pytest.raises(ValueError):
        interpolated_median(list(zip(_brackets((0, 10), (10, None)), [0, 0])))


def _earnings_table():
    rows = [("B20001e1", ("Total",))]
    for sex, first in (("Male", 2), ("Female", 6)):
        rows.append((f"B20001e{first}", ("Total", sex)))
        for offset, label in enumerate(("Less than $10 000", "$10 000 to $19 999", "$20 000 or more"), start=1):
            rows.append((f"B20001e{first + offset}", ("Total", sex, label)))
    return CensusTable("B20001", "Sex By Earnings", "Earners", tuple(rows))


def test_group_picks_one_part_and_female_does_not_match_male():
    sets, parents = bracket_sets(_earnings_table(), "Male")
    assert parents == [("Total", "Male")]
    assert [bracket.table_id for bracket in sets[0]] == ["B20001e3", "B20001e4", "B20001e5"]
    _, parents = bracket_sets(_earnings_table(), "female")
    assert parents == [("Total", "Female")]


def test_a_median_table_is_swapped_for_its_bracket_table(monkeypatch):
    asked = []

    def fake_table_variables(number, year):
        asked.append(number)
        return _earnings_table()

    monkeypatch.setattr("census.tools.distribution.table_variables", fake_table_variables)
    monkeypatch.setattr("census.tools.distribution._summed", lambda columns, year, prefix: [1.0] * len(columns))
    text = median_for_prefix("B20002", "26", "Michigan", "Female")
    assert asked == ["B20001"]
    assert text.startswith("B20002 holds block-group medians, so its bracket table B20001 was used.")


def test_without_group_every_part_with_brackets_is_returned():
    _, parents = bracket_sets(_earnings_table())
    assert parents == [("Total", "Male"), ("Total", "Female")]
