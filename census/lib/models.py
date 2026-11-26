from functools import cache

from langchain.chat_models import init_chat_model
from langchain_core.language_models import BaseChatModel

from ..settings import settings

# Chat Completions accepts tool calls on these models only when reasoning is off.
# The API default is medium, and that pass does not fit the turn clock either.
_REASONING_OFF_FOR_TOOLS = ("gpt-6-luna", "gpt-6-sol")


def _openai_kwargs(name: str) -> dict:
    kwargs: dict = {"timeout": settings.model_timeout_seconds}
    model_id = name.split(":", 1)[-1]
    if model_id.startswith(_REASONING_OFF_FOR_TOOLS):
        kwargs["reasoning_effort"] = "none"
    return kwargs


@cache
def load_model(name: str) -> BaseChatModel:
    """One shared instance per name, e.g. "openai:gpt-6-luna"."""
    return init_chat_model(name, **_openai_kwargs(name))


def get_model(role: str) -> BaseChatModel:
    """The model configured for a role in settings, e.g. get_model("supervisor") reads model_supervisor."""
    return load_model(getattr(settings, f"model_{role}"))
