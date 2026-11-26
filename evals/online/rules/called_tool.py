"""Score whether a root run called at least one tool.

PROJECT is the tracing project, defaulting to LANGSMITH_PROJECT. FILTER selects which runs
are scored. SAMPLING_RATE is the fraction of those runs that are scored, from 0 to 1.
"""

FILTER = "eq(is_root, true)"
SAMPLING_RATE = 1


def perform_eval(run):
    outputs = run.get("outputs") or {}
    called = any(
        isinstance(message, dict) and message.get("tool_calls")
        for message in outputs.get("messages") or []
    )
    return {"called_tool": called}
