"""Fixed replies used when the agent does not get another model call.

Raw tool output is never shown to the person. It can be catalog metadata, an
intermediate query, or rows that do not answer the question yet.
"""

NO_TIME = (
    "I could not work that out in time. "
    "Try a narrower question, for example one measure for one state or county."
)
TOO_MANY_STEPS = (
    "I could not work that out within the steps I have for one question. "
    "Try a narrower question, for example one measure for one state or county."
)
COULD_NOT_COMPLETE = (
    "This question could not be completed. Try again, or name the place and the measure more narrowly."
)
FINAL_TURN_INSTRUCTION = (
    "This is your last turn. Do not call any tools. "
    "Answer only from the tool results already in the conversation. "
    "If a tool failed or returned nothing, say that this dataset did not return the figure. "
    "Do not supply a number from general knowledge."
)


def time_action(elapsed: float, timeout: float, reserve: float, final_turn_used: bool) -> str:
    """What the timer should do before the next model call: continue, final, or stop."""
    if elapsed >= timeout:
        return "stop"
    if elapsed >= max(timeout - reserve, 0):
        if final_turn_used:
            return "stop"
        return "final"
    return "continue"
