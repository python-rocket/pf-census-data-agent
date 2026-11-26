"""Ask one question from the terminal and print the tools and the answer.

    python -m scripts.ask "How many people live in California?"
"""

import sys

from census.lib.messages import tool_call_names
from census.run import answer_of, new_thread_id, run_turn
from census.settings import settings


def main() -> None:
    question = " ".join(sys.argv[1:]).strip() or "How many people live in California?"
    user = settings.app_username or "demo"
    state = run_turn(new_thread_id(), user, question)
    names = tool_call_names(state.get("messages") or [])
    print("TOOLS:", ", ".join(names) or "(none)")
    print("ANSWER:", answer_of(state))


if __name__ == "__main__":
    main()
