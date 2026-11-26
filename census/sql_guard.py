import re

_ALLOWED = re.compile(r"^\s*(SELECT|WITH|SHOW|DESCRIBE|DESC)\b", re.IGNORECASE)
_FORBIDDEN = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|TRUNCATE|MERGE|COPY|PUT|GET|GRANT|REVOKE|CALL|EXECUTE|REMOVE|UNDROP|USE)\b",
    re.IGNORECASE,
)


def read_only_sql(query: str) -> str:
    """Return the statement when it is one read-only query. Otherwise raise ValueError."""
    text = query.strip()
    if text.endswith(";"):
        text = text[:-1].strip()
    if not text:
        raise ValueError("The query is empty.")
    if ";" in text:
        raise ValueError("Only one statement is allowed.")
    if not _ALLOWED.match(text) or _FORBIDDEN.search(text):
        raise ValueError("Only a single SELECT, WITH, SHOW, or DESCRIBE statement is allowed.")
    return text
