from langchain.agents import create_agent
from langchain.agents.middleware import ToolCallLimitMiddleware, ToolErrorMiddleware

from census.context import CensusContext
from census.lib.models import get_model
from census.middleware import (
    QuietModelCallLimit,
    input_block,
    add_state_codes,
    add_table_titles,
    log_after_model,
    log_before_model,
    model_from_context,
    require_user,
    turn_time_limit,
)
from census.prompts import load_prompt
from census.settings import settings
from census.tool_errors import on_tool_error
from census.tools.catalog import get_table_for_variable, search_variables, variables_in_table
from census.tools.distribution import census_median
from census.tools.metrics import census_metric
from census.tools.playbooks import search_playbooks
from census.tools.sql import run_sql


def agent_instructions() -> str:
    knowledge = settings.knowledge_dir
    parts = [
        load_prompt("agent"),
        (knowledge / "data_meaning.md").read_text(encoding="utf-8").strip(),
        (knowledge / "data_structure.md").read_text(encoding="utf-8").strip(),
    ]
    return "\n\n".join(parts)


def build_agent(**kwargs):
    """kwargs go to create_agent, for example a checkpointer when running outside langgraph dev."""
    return create_agent(
        model=get_model("agent"),
        tools=[census_metric, census_median, variables_in_table, search_variables, get_table_for_variable, run_sql, search_playbooks],
        system_prompt=agent_instructions(),
        context_schema=CensusContext,
        middleware=[
            require_user,
            input_block,
            turn_time_limit,
            QuietModelCallLimit(run_limit=settings.run_model_call_limit, exit_behavior="end"),
            ToolCallLimitMiddleware(
                tool_name="run_sql",
                run_limit=settings.run_sql_call_limit,
                exit_behavior="continue",
            ),
            ToolErrorMiddleware(on_error=on_tool_error),
            log_before_model,
            log_after_model,
            add_state_codes,
            add_table_titles,
            model_from_context,
        ],
        **kwargs,
    )


agent = build_agent()
