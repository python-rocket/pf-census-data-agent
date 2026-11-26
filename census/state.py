from typing_extensions import NotRequired

from langgraph.graph import MessagesState


class CensusState(MessagesState):
    """Shared state. in_scope is set by the validator and read by the router."""

    in_scope: NotRequired[bool | None]
