from pathlib import Path

from dotenv import load_dotenv
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[1]

# API clients read their keys from os.environ, so the file is loaded there too, not only into Settings.
load_dotenv(ROOT / ".env")


class Settings(BaseSettings):
    """Everything that changes between machines. Override any field in .env."""

    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore", protected_namespaces=())

    # Small current model. Reasoning stays off in load_model so tool calls fit the turn clock.
    model_agent: str = "openai:gpt-6-luna"
    model_validator: str = "openai:gpt-6-luna"
    # Stronger than the agent. Grades the eval set and the online traces. Not on the user-facing clock.
    model_eval_judge: str = "openai:gpt-6-sol"

    snowflake_account: str = ""
    snowflake_user: str = ""
    snowflake_password: str = ""
    snowflake_warehouse: str = ""
    snowflake_role: str = ""
    snowflake_database: str = ""
    snowflake_schema: str = "PUBLIC"

    app_username: str = ""
    app_password: str = ""

    # Whole turn, including the scope check. Stop new tool calls before this so one
    # model call can still write the answer. The hard limit is 60 seconds.
    turn_timeout_seconds: float = 50
    final_answer_reserve_seconds: float = 8
    run_model_call_limit: int = 20
    run_sql_call_limit: int = 20
    model_timeout_seconds: float = 20
    snowflake_statement_timeout_seconds: int = 15
    sql_row_limit: int = 200

    knowledge_dir: Path = ROOT / "census" / "knowledge"
    server_url: str = "http://localhost:2026"
    cache_dir: Path = ROOT / ".cache"


settings = Settings()
