"""Turn a failed tool into a short message the model can read. The user does not see this directly."""

import re

_SECRET = re.compile(r"(?i)\b(password|secret|token|api[_-]?key)\s*[=:]\s*\S+")


def _detail(exc: Exception) -> str:
    text = " ".join(str(exc).split())
    text = _SECRET.sub(r"\1=[redacted]", text)
    return text[:500]


def on_tool_error(exc: Exception, request) -> str:
    name = request.tool_call.get("name", "tool")
    detail = _detail(exc)
    if isinstance(exc, ValueError):
        return f"`{name}` was rejected: {detail}"
    return (
        f"`{name}` failed ({type(exc).__name__}): {detail} "
        "No rows were returned. If you can correct the query, call the tool again. "
        "Do not invent a number."
    )
