"""Read messages whether they are LangChain objects (inside the graph) or dicts (from the server API)."""

import re

_UNESCAPED_DOLLAR = re.compile(r"(?<!\\)\$")


def content_text(content) -> str:
    """Plain text from message content: a string, or a list of text blocks."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict) and block.get("text"):
                parts.append(str(block["text"]))
        return "\n".join(parts)
    if content is None:
        return ""
    return str(content)


def _field(message, name: str):
    if isinstance(message, dict):
        return message.get(name)
    return getattr(message, name, None)


def is_ai(message) -> bool:
    return _field(message, "type") in ("ai", "AIMessage", "AIMessageChunk") or _field(message, "role") == "assistant"


def last_ai_text(messages) -> str:
    """Text of the last AI message that has any text."""
    for message in reversed(messages or []):
        if is_ai(message):
            text = content_text(_field(message, "content")).strip()
            if text:
                return text
    return ""


def tool_call_names(messages) -> list[str]:
    """Names of every tool the model called, in order. Includes built-in server tools such as web_search."""
    names = []
    for message in messages or []:
        calls = _field(message, "tool_calls") or []
        names.extend(call["name"] for call in calls if call.get("name"))
        content = _field(message, "content")
        if not isinstance(content, list):
            continue
        for block in content:
            if not isinstance(block, dict):
                continue
            kind = block.get("type")
            if kind == "server_tool_call" and block.get("name"):
                names.append(block["name"])
            elif kind == "web_search_call":
                names.append("web_search")
            elif kind == "function_call" and block.get("name") and not calls:
                names.append(block["name"])
    return names


def escape_dollars(text: str) -> str:
    """Streamlit markdown reads text between two $ signs as LaTeX. Answers quote dollar amounts."""
    return _UNESCAPED_DOLLAR.sub(r"\\$", text)


def transcript(messages) -> str:
    """One line per message, "type: text". For prompts that read a whole conversation."""
    return "\n".join(f"{_field(m, 'type')}: {content_text(_field(m, 'content'))}" for m in messages or [])
