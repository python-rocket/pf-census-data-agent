"""Build the graph and check its shape. No model is called."""

from census.agents.census import agent
from census.graphs.workflow import graph
from census.prompts import load_prompt
from census.settings import ROOT


def test_every_prompt_file_loads():
    for path in (ROOT / "census" / "prompts").glob("*.md"):
        assert load_prompt(path.stem)


def test_workflow_validates_then_calls_the_agent():
    edges = {(edge.source, edge.target) for edge in graph.get_graph().edges}
    assert ("__start__", "validate") in edges
    assert ("validate", "agent") in edges


def test_agent_has_snowflake_tools():
    tools = set(agent.get_graph().nodes["tools"].data.tools_by_name)
    assert {
        "census_metric",
        "census_median",
        "run_sql",
        "variables_in_table",
        "search_variables",
        "get_table_for_variable",
        "search_playbooks",
    } <= tools
