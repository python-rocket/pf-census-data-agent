from langchain_core.messages import AIMessage, HumanMessage

from census.lib.messages import content_text, escape_dollars, last_ai_text, tool_call_names


def test_dollar_amounts_are_not_read_as_latex():
    text = "about **$157,368**. The next highest are Morris County ($156,161)"
    assert escape_dollars(text) == r"about **\$157,368**. The next highest are Morris County (\$156,161)"


def test_an_escaped_dollar_is_not_escaped_twice():
    assert escape_dollars(r"\$5 and $6") == r"\$5 and \$6"


def test_content_text_joins_text_blocks():
    assert content_text([{"type": "text", "text": "a"}, {"type": "reasoning"}, "b"]) == "a\nb"


def test_last_ai_text_skips_empty_tool_call_messages():
    messages = [
        HumanMessage("hi"),
        AIMessage("first"),
        AIMessage("", tool_calls=[{"name": "run_sql", "args": {}, "id": "1"}]),
    ]
    assert last_ai_text(messages) == "first"


def test_tool_call_names_reads_objects_and_api_dicts():
    obj = AIMessage("", tool_calls=[{"name": "run_sql", "args": {}, "id": "1"}])
    api = {"type": "ai", "tool_calls": [{"name": "list_variables"}], "content": []}
    assert tool_call_names([obj, api]) == ["run_sql", "list_variables"]
