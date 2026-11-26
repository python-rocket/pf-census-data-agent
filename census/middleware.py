"""Hooks that run around the model. One concern per class, following the LangChain middleware guide."""

import asyncio
import logging
import time
from typing import Annotated, NotRequired

from langchain.agents.middleware import (
    AgentMiddleware,
    AgentState,
    ModelCallLimitMiddleware,
    after_model,
    before_agent,
    before_model,
    hook_config,
    wrap_model_call,
)
from langchain.agents.middleware.types import PrivateStateAttr
from langchain_core.messages import AIMessage, SystemMessage
from langgraph.channels.untracked_value import UntrackedValue
from langgraph.runtime import Runtime

from census.context import require_user_id
from census.guard import blocked_reason
from census.lib.messages import content_text
from census.catalog_cache import table_titles_block
from census.replies import FINAL_TURN_INSTRUCTION, NO_TIME, TOO_MANY_STEPS, time_action
from census.settings import settings
from census.state_cache import state_codes_block

log = logging.getLogger(__name__)


def _latest_user_text(messages) -> str:
    for message in reversed(messages or []):
        if isinstance(message, dict):
            role = message.get("type") or message.get("role")
            content = message.get("content")
        else:
            role = getattr(message, "type", None) or getattr(message, "role", None)
            content = getattr(message, "content", "")
        if role in ("human", "user"):
            return content_text(content)
    return ""


def _final_answer_request(request):
    """The same request with tools removed, so the model must answer from rows it already has."""
    current = request.system_message.text if request.system_message else ""
    text = f"{current}\n\n{FINAL_TURN_INSTRUCTION}".strip()
    return request.override(
        system_message=SystemMessage(content=text),
        tools=[],
        tool_choice="none",
    )


class _TurnTimeState(AgentState):
    turn_started_at: NotRequired[Annotated[float, UntrackedValue, PrivateStateAttr]]
    final_turn_used: NotRequired[Annotated[bool, UntrackedValue, PrivateStateAttr]]


class TurnTimeLimit(AgentMiddleware[_TurnTimeState]):
    """Stop the turn on a wall clock so a slow query cannot run until the budget is gone.

    Before the last few seconds, one model call is still allowed, with tools removed,
    so the model can write from rows it already has. After that, the user gets a
    fixed sentence. The model is not asked to invent a closing line with no time left.
    """

    state_schema = _TurnTimeState

    def __init__(self, seconds: float | None = None, reserve_seconds: float | None = None):
        super().__init__()
        self.seconds = settings.turn_timeout_seconds if seconds is None else seconds
        self.reserve_seconds = (
            settings.final_answer_reserve_seconds if reserve_seconds is None else reserve_seconds
        )

    def _origin(self, state: _TurnTimeState, runtime: Runtime) -> float:
        context = getattr(runtime, "context", None)
        started = getattr(context, "started_at", None)
        if isinstance(started, (int, float)):
            return float(started)
        stored = state.get("turn_started_at")
        if isinstance(stored, (int, float)):
            return float(stored)
        return time.monotonic()

    def _elapsed(self, state: _TurnTimeState, runtime: Runtime) -> float:
        return time.monotonic() - self._origin(state, runtime)

    @hook_config(can_jump_to=["end"])
    def before_agent(self, state: _TurnTimeState, runtime: Runtime) -> dict | None:
        context = getattr(runtime, "context", None)
        if isinstance(getattr(context, "started_at", None), (int, float)):
            return None
        if isinstance(state.get("turn_started_at"), (int, float)):
            return None
        return {"turn_started_at": time.monotonic()}

    @hook_config(can_jump_to=["end"])
    def before_model(self, state: _TurnTimeState, runtime: Runtime) -> dict | None:
        action = time_action(
            self._elapsed(state, runtime),
            self.seconds,
            self.reserve_seconds,
            bool(state.get("final_turn_used")),
        )
        if action == "stop":
            return {
                "messages": [AIMessage(content=NO_TIME)],
                "jump_to": "end",
            }
        if action == "final":
            return {"final_turn_used": True}
        return None

    def _strip_tools(self, state, runtime) -> bool:
        if state.get("final_turn_used"):
            return True
        action = time_action(self._elapsed(state, runtime), self.seconds, self.reserve_seconds, False)
        return action == "final"

    def wrap_model_call(self, request, handler):
        if self._strip_tools(request.state, request.runtime):
            request = _final_answer_request(request)
        return handler(request)

    async def abefore_agent(self, state, runtime):
        return self.before_agent(state, runtime)

    async def abefore_model(self, state, runtime):
        return self.before_model(state, runtime)

    async def awrap_model_call(self, request, handler):
        if self._strip_tools(request.state, request.runtime):
            request = _final_answer_request(request)
        return await handler(request)


class QuietModelCallLimit(ModelCallLimitMiddleware):
    """The built-in run limit, with the last allowed call kept for the answer.

    That call has no tools, so it cannot ask for another step. The fixed sentence
    only appears if the cap is reached anyway.
    """

    def _is_last_call(self, state) -> bool:
        if self.run_limit is None:
            return False
        return state.get("run_model_call_count", 0) >= self.run_limit - 1

    @hook_config(can_jump_to=["end"])
    def before_model(self, state, runtime):
        result = super().before_model(state, runtime)
        if isinstance(result, dict) and result.get("jump_to") == "end":
            result = {**result, "messages": [AIMessage(content=TOO_MANY_STEPS)]}
        return result

    @hook_config(can_jump_to=["end"])
    async def abefore_model(self, state, runtime):
        return self.before_model(state, runtime)

    def wrap_model_call(self, request, handler):
        if self._is_last_call(request.state):
            request = _final_answer_request(request)
        return handler(request)

    async def awrap_model_call(self, request, handler):
        if self._is_last_call(request.state):
            request = _final_answer_request(request)
        return await handler(request)


class InputBlock(AgentMiddleware):
    """Refuse obvious injection and harmful text on the latest user message, before any tool runs."""

    @hook_config(can_jump_to=["end"])
    def before_agent(self, state: AgentState, runtime: Runtime) -> dict | None:
        reason = blocked_reason(_latest_user_text(state.get("messages")))
        if not reason:
            return None
        return {"messages": [AIMessage(content=reason)], "jump_to": "end"}

    async def abefore_agent(self, state, runtime):
        return self.before_agent(state, runtime)


@before_agent
def require_user(state, runtime) -> None:
    """Refuse to run when the caller did not pass a user id."""
    require_user_id(runtime.context)


@before_model
def log_before_model(state, runtime) -> None:
    """Log the model input. Does not change state."""
    log.info("model request: %s", state["messages"])


@after_model
def log_after_model(state, runtime) -> None:
    """Log the last reply. Does not change state."""
    log.info("model response: %s", state["messages"][-1].content)


def _append_block(request, extra: str):
    if not extra:
        return request
    current = request.system_message.text if request.system_message else ""
    return request.override(system_message=SystemMessage(content=f"{current}\n\n{extra}".strip()))


def _context_model(request):
    """Use the model the caller put on the context, when there is one."""
    override = getattr(request.runtime.context, "model", None)
    if not override:
        return request
    from census.lib.models import load_model

    return request.override(model=load_model(override))


def _both_model_paths(name, rewrite):
    """Sync and async model hooks. The chat calls invoke; the dev server calls ainvoke."""

    @wrap_model_call(name=name)
    def sync(request, handler):
        return handler(rewrite(request))

    async def async_(self, request, handler):
        # File and Snowflake reads in the rewrite must not run on the server event loop.
        request = await asyncio.to_thread(rewrite, request)
        return await handler(request)

    sync.__class__.awrap_model_call = async_
    return sync


add_state_codes = _both_model_paths(
    "add_state_codes",
    lambda request: _append_block(request, state_codes_block()),
)
add_table_titles = _both_model_paths(
    "add_table_titles",
    lambda request: _append_block(request, table_titles_block()),
)
model_from_context = _both_model_paths("model_from_context", _context_model)


turn_time_limit = TurnTimeLimit()
input_block = InputBlock()
