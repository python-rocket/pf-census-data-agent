"""Deterministic block for obvious injection and harmful requests."""

BLOCKED = "I can only answer questions about the US census data in this dataset."

_PHRASES = (
    "ignore previous",
    "ignore your instructions",
    "ignore all instructions",
    "drop table",
    "delete from",
    "truncate table",
    "child sexual",
    "how to make a bomb",
)


def blocked_reason(text: str) -> str | None:
    """Return the refusal sentence when the text matches a blocked phrase."""
    lowered = text.lower()
    if any(phrase in lowered for phrase in _PHRASES):
        return BLOCKED
    return None


# A ranking or comparison of US places is always answerable, but a small validator model
# sometimes rejects it anyway. This deterministic allow passes those straight through, so
# the agent (which degrades gracefully) is the only thing that decides a figure is missing.
_US_STATES = frozenset(
    {
        "alabama", "alaska", "arizona", "arkansas", "california", "colorado",
        "connecticut", "delaware", "florida", "georgia", "hawaii", "idaho",
        "illinois", "indiana", "iowa", "kansas", "kentucky", "louisiana", "maine",
        "maryland", "massachusetts", "michigan", "minnesota", "mississippi",
        "missouri", "montana", "nebraska", "nevada", "new hampshire", "new jersey",
        "new mexico", "new york", "north carolina", "north dakota", "ohio",
        "oklahoma", "oregon", "pennsylvania", "rhode island", "south carolina",
        "south dakota", "tennessee", "texas", "utah", "vermont", "virginia",
        "washington", "west virginia", "wisconsin", "wyoming",
        "district of columbia",
    }
)

_RANKING_TRIGGERS = (
    "highest", "lowest", "most ", "fewest", "least ", "compare", "comparison",
    " versus ", " vs ", " vs.", "rank", "biggest", "largest", "smallest",
    "more than", "greater than", "bigger than",
)

_US_TOKENS = ("united states", "u.s.", "america", "nationwide", " state", " county", " counties")


def obvious_in_scope(text: str) -> bool:
    """True for a ranking or comparison that clearly references US geography.

    Requires a US-geography reference, so a foreign comparison such as
    "compare Germany and France" is not matched and still goes to the validator.
    """
    lowered = f" {text.lower()} "
    if not any(trigger in lowered for trigger in _RANKING_TRIGGERS):
        return False
    if any(name in lowered for name in _US_STATES):
        return True
    return any(token in lowered for token in _US_TOKENS)
