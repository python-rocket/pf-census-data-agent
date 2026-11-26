from dataclasses import dataclass


@dataclass
class CensusContext:
    """Set per run by the caller. Studio shows these as the context fields."""

    user_id: str
    # Overrides the configured model for this run, e.g. "openai:gpt-6-sol". Empty keeps the default.
    model: str | None = None
    # time.monotonic() when the turn started. The agent timer uses this so the scope check counts too.
    started_at: float | None = None


def require_user_id(context) -> str:
    user_id = getattr(context, "user_id", None)
    if not user_id:
        raise ValueError("No user_id in context. Refusing to run without a user.")
    return user_id
