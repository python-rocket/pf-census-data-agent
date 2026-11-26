import time
from uuid import uuid4

from langgraph.checkpoint.memory import MemorySaver

from census.context import CensusContext
from census.graphs.workflow import build_workflow
from census.lib.messages import last_ai_text, tool_call_names
from census.settings import settings

_graph = None
# One tool round is 8 graph steps: 3 hooks before the model, the model, 3 hooks after it, the tools.
# The model call cap must stop a turn before LangGraph's recursion limit does.
RECURSION_LIMIT = settings.run_model_call_limit * 10


def get_graph():
    """One in-process graph. Threads live until this process stops."""
    global _graph
    if _graph is None:
        _graph = build_workflow(checkpointer=MemorySaver())
    return _graph


def run_turn(thread_id: str, user_id: str, text: str, model: str | None = None) -> dict:
    context = CensusContext(user_id=user_id, model=model or None, started_at=time.monotonic())
    return get_graph().invoke(
        {"messages": [{"role": "user", "content": text}]},
        config={"configurable": {"thread_id": thread_id}, "recursion_limit": RECURSION_LIMIT},
        context=context,
    )


def new_thread_id() -> str:
    return str(uuid4())


def answer_of(state: dict) -> str:
    return last_ai_text(state.get("messages") or [])


def tools_of(state: dict) -> list[str]:
    return tool_call_names(state.get("messages") or [])
