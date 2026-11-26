from census.agents.census import agent
from census.run import RECURSION_LIMIT
from census.settings import settings


def test_the_model_call_cap_is_reached_before_the_recursion_limit():
    nodes = [name for name in agent.get_graph().nodes if name not in ("__start__", "__end__")]
    per_round = len([n for n in nodes if n.endswith((".before_model", ".after_model"))]) + 2
    assert settings.run_model_call_limit * per_round + len(nodes) < RECURSION_LIMIT
