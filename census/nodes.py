from langchain_core.messages import AIMessage
from langchain_core.runnables.config import ensure_config
from pydantic import BaseModel

from census.guard import obvious_in_scope
from census.lib.messages import content_text, is_ai
from census.lib.models import get_model
from census.prompts import load_prompt


class ScopeCheck(BaseModel):
    in_scope: bool
    reason: str


def _latest_user_text(messages) -> str:
    for message in reversed(messages or []):
        if is_ai(message):
            continue
        role = message.get("role") if isinstance(message, dict) else getattr(message, "type", None)
        if role in ("human", "user") or getattr(message, "type", None) == "human":
            content = message.get("content") if isinstance(message, dict) else message.content
            return content_text(content)
    return ""


def validate_question(state, runtime):
    """Reject questions this census dataset cannot answer. Ambiguous census questions pass through."""
    question = _latest_user_text(state["messages"])
    if obvious_in_scope(question):
        return {"in_scope": True}
    checker = get_model("validator").with_structured_output(ScopeCheck)
    result = checker.invoke(
        [
            {"role": "system", "content": load_prompt("validator")},
            {"role": "user", "content": question or "(empty)"},
        ],
        config=ensure_config(),
    )
    if result.in_scope:
        return {"in_scope": True}
    reason = result.reason.strip() or "I can only answer questions about the US census data in this dataset."
    return {"in_scope": False, "messages": [AIMessage(content=reason)]}
