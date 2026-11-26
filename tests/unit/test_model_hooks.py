"""The dev server calls the agent asynchronously. A sync-only model hook crashes that path."""

import asyncio

from langchain.agents.middleware import AgentMiddleware

from census.middleware import add_state_codes, add_table_titles, model_from_context


def test_model_hooks_implement_the_async_server_path():
    for hook in (add_state_codes, add_table_titles, model_from_context):
        assert hook.__class__.awrap_model_call is not AgentMiddleware.awrap_model_call


def test_async_state_codes_hook_awaits_the_model(monkeypatch):
    monkeypatch.setattr("census.middleware.state_codes_block", lambda: "CA 06")
    seen = {}

    class _Request:
        system_message = type("Message", (), {"text": "Base."})()

        def override(self, **kwargs):
            seen.update(kwargs)
            return self

    async def handler(request):
        return "ok"

    result = asyncio.run(add_state_codes.awrap_model_call(_Request(), handler))
    assert result == "ok"
    assert "CA 06" in seen["system_message"].content
