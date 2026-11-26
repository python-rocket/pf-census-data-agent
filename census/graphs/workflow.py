"""Graph id `census`: a scope check, then one agent with Snowflake tools."""

from langgraph.graph import END, START, StateGraph

from census.agents.census import agent
from census.context import CensusContext
from census.nodes import validate_question
from census.state import CensusState


def route_after_validation(state: CensusState) -> str:
    if state.get("in_scope") is False:
        return END
    return "agent"


def build_workflow(**compile_kwargs):
    """compile_kwargs go to compile(), for example a checkpointer when running outside langgraph dev."""
    graph = StateGraph(CensusState, context_schema=CensusContext)
    graph.add_node("validate", validate_question)
    graph.add_node("agent", agent)
    graph.add_edge(START, "validate")
    graph.add_conditional_edges("validate", route_after_validation, {"agent": "agent", END: END})
    graph.add_edge("agent", END)
    return graph.compile(**compile_kwargs)


graph = build_workflow()
