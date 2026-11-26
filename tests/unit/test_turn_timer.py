from langchain_core.messages import SystemMessage, ToolMessage

from census.middleware import QuietModelCallLimit, TurnTimeLimit
from census.replies import NO_TIME, TOO_MANY_STEPS


class _Runtime:
    def __init__(self, started_at=None):
        self.context = type("Context", (), {"started_at": started_at})()


def test_the_budget_stops_with_the_canned_sentence(monkeypatch):
    monkeypatch.setattr("census.middleware.time.monotonic", lambda: 100.0)
    state = {"messages": [], "turn_started_at": 40.0}
    result = TurnTimeLimit(seconds=50, reserve_seconds=8).before_model(state, _Runtime())
    assert result["jump_to"] == "end"
    assert result["messages"][0].content == NO_TIME


def test_raw_tool_output_is_never_shown_on_timeout(monkeypatch):
    monkeypatch.setattr("census.middleware.time.monotonic", lambda: 100.0)
    state = {
        "messages": [ToolMessage(content="TABLE_ID | TABLE_NUMBER\nB19313e1 | B19313", tool_call_id="1")],
        "turn_started_at": 40.0,
    }
    result = TurnTimeLimit(seconds=50, reserve_seconds=8).before_model(state, _Runtime())
    assert result["messages"][0].content == NO_TIME
    assert "B19313" not in result["messages"][0].content


def test_the_reserve_window_allows_one_final_call(monkeypatch):
    monkeypatch.setattr("census.middleware.time.monotonic", lambda: 42.0)
    state = {"messages": [], "turn_started_at": 0.0}
    result = TurnTimeLimit(seconds=50, reserve_seconds=8).before_model(state, _Runtime())
    assert result == {"final_turn_used": True}


def test_the_final_call_has_no_tools():
    seen = {}

    class _Request:
        system_message = SystemMessage(content="Be careful.")
        state = {"final_turn_used": True, "messages": []}
        runtime = _Runtime()

        def override(self, **kwargs):
            seen.update(kwargs)
            return self

    def handler(request):
        return "called"

    assert TurnTimeLimit(seconds=50, reserve_seconds=8).wrap_model_call(_Request(), handler) == "called"
    assert seen["tools"] == []
    assert seen["tool_choice"] == "none"
    assert "last turn" in seen["system_message"].content.lower()


def _wrap_with_count(count):
    seen = {}

    class _Request:
        system_message = SystemMessage(content="Be careful.")
        state = {"run_model_call_count": count, "messages": []}

        def override(self, **kwargs):
            seen.update(kwargs)
            return self

    QuietModelCallLimit(run_limit=20, exit_behavior="end").wrap_model_call(_Request(), lambda r: r)
    return seen


def test_the_last_allowed_call_has_no_tools():
    seen = _wrap_with_count(19)
    assert seen["tools"] == []
    assert seen["tool_choice"] == "none"
    assert "last turn" in seen["system_message"].content.lower()


def test_earlier_calls_keep_their_tools():
    assert _wrap_with_count(18) == {}


def test_model_call_limit_says_steps_not_time():
    state = {
        "messages": [ToolMessage(content="STATE_FIPS | INCOME\n11 | 58654.7", tool_call_id="1")],
        "run_model_call_count": 6,
        "thread_model_call_count": 6,
    }
    result = QuietModelCallLimit(run_limit=6, exit_behavior="end").before_model(state, _Runtime())
    assert result["jump_to"] == "end"
    assert result["messages"][0].content == TOO_MANY_STEPS
    assert "Model call limits exceeded" not in result["messages"][0].content
