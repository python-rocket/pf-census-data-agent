import pytest

from census.tool_errors import on_tool_error
from census.tools.sql import run_sql


class _Request:
    tool_call = {"name": "run_sql", "id": "1"}


def test_a_rejected_query_keeps_the_guard_message():
    text = on_tool_error(ValueError("Only a single SELECT, WITH, SHOW, or DESCRIBE statement is allowed."), _Request())
    assert "run_sql" in text
    assert "SELECT" in text


def test_a_sql_error_is_shown_so_the_model_can_retry():
    text = on_tool_error(
        RuntimeError("000904 (42000): SQL compilation error: invalid identifier 'B01001E1'"),
        _Request(),
    )
    assert "invalid identifier" in text
    assert "B01001E1" in text
    assert "call the tool again" in text
    assert "Do not invent a number" in text


def test_a_password_in_an_error_is_redacted():
    text = on_tool_error(RuntimeError("login failed password=secret"), _Request())
    assert "secret" not in text
    assert "password=[redacted]" in text


def test_run_sql_raises_instead_of_returning_the_error():
    with pytest.raises(ValueError, match="SELECT"):
        run_sql.func("DELETE FROM census")
