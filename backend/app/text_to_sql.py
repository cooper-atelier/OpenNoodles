from __future__ import annotations

import json
import logging
import re

import sqlparse
from openai import OpenAI
from pydantic import BaseModel
from langsmith import traceable
from supabase import create_client

from app.config import settings

logger = logging.getLogger(__name__)

_client = OpenAI(
    base_url=settings.llm_base_url,
    api_key=settings.llm_api_key,
)

_supabase = create_client(settings.supabase_url, settings.supabase_service_key)

# Schema description given to the LLM for SQL generation
QUERYABLE_SCHEMA = """
Available tables (all scoped to the current user via user_id = $1):

1. documents (id UUID, user_id UUID, filename TEXT, file_size INT, mime_type TEXT, status TEXT, chunk_count INT, created_at TIMESTAMPTZ, error_message TEXT, metadata JSONB)
   - status: 'queued', 'processing', 'completed', 'failed', 'skipped'
   - metadata: contains document_type, language, topics[], summary

2. chunks (id UUID, document_id UUID, content TEXT, chunk_index INT, token_count INT, created_at TIMESTAMPTZ)
   - Join to documents via document_id

3. threads (id UUID, user_id UUID, title TEXT, created_at TIMESTAMPTZ, updated_at TIMESTAMPTZ)

4. messages (id UUID, thread_id UUID, user_id UUID, role TEXT, content TEXT, sources JSONB, created_at TIMESTAMPTZ)
   - role: 'user' or 'assistant'
   - Join to threads via thread_id

RULES:
- Every query MUST filter by user_id = $1 (or join to a table that does)
- SELECT only — no INSERT, UPDATE, DELETE, DROP, ALTER, TRUNCATE, CREATE
- Use $1 as the placeholder for user_id (it will be parameterized)
"""

FORBIDDEN_KEYWORDS = re.compile(
    r'\b(INSERT|UPDATE|DELETE|DROP|ALTER|TRUNCATE|CREATE|GRANT|REVOKE|EXECUTE|COPY)\b',
    re.IGNORECASE,
)

PG_FUNCTION_PATTERN = re.compile(r'\bpg_\w+\s*\(', re.IGNORECASE)


class SQLQuery(BaseModel):
    sql: str
    explanation: str


@traceable(name="generate_sql", run_type="chain")
def generate_sql(query: str, user_settings: dict | None = None) -> SQLQuery:
    """Use LLM to generate a SQL query from natural language."""
    if user_settings:
        client = OpenAI(
            base_url=user_settings["llm_base_url"],
            api_key=user_settings["llm_api_key"],
        )
        model = user_settings.get("llm_model", settings.llm_model)
    else:
        client = _client
        model = settings.llm_model

    max_rows = settings.text_to_sql_max_rows

    response = client.chat.completions.create(
        model=model,
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a SQL query generator. Given the schema below and a user question, "
                    "generate a read-only SELECT query.\n\n"
                    f"{QUERYABLE_SCHEMA}\n\n"
                    f"IMPORTANT: Limit results to {max_rows} rows maximum.\n"
                    "Respond with ONLY a raw JSON object (no markdown, no code fences):\n"
                    '{"sql": "SELECT ...", "explanation": "This query ..."}\n'
                ),
            },
            {"role": "user", "content": query},
        ],
        temperature=0,
    )

    raw = response.choices[0].message.content
    if not raw:
        raise ValueError("LLM returned empty response for SQL generation")

    parsed = json.loads(raw.strip())
    return SQLQuery.model_validate(parsed)


def validate_sql(sql: str) -> tuple[bool, str]:
    """Validate SQL for safety. Returns (is_valid, error_message)."""
    # Parse with sqlparse
    statements = sqlparse.parse(sql)

    # Must be exactly one statement
    if len(statements) != 1:
        return False, "Only single SQL statements are allowed."

    stmt = statements[0]

    # Must be a SELECT (DML type)
    if stmt.get_type() != "SELECT":
        return False, f"Only SELECT statements are allowed, got: {stmt.get_type()}"

    # Check for forbidden keywords
    match = FORBIDDEN_KEYWORDS.search(sql)
    if match:
        return False, f"Forbidden keyword: {match.group()}"

    # Check for pg_* functions
    if PG_FUNCTION_PATTERN.search(sql):
        return False, "PostgreSQL system functions (pg_*) are not allowed."

    # Must contain $1 for user_id parameterization
    if "$1" not in sql:
        return False, "Query must include $1 placeholder for user_id scoping."

    return True, ""


@traceable(name="execute_structured_query", run_type="tool")
def execute_structured_query(
    query: str,
    user_id: str,
    user_settings: dict | None = None,
) -> tuple[str, list[dict]]:
    """Generate, validate, and execute a SQL query. Returns (result_string, sources)."""
    try:
        sql_query = generate_sql(query, user_settings)
    except Exception as e:
        logger.exception("Failed to generate SQL")
        return f"Failed to generate SQL query: {e}", []

    is_valid, error = validate_sql(sql_query.sql)
    if not is_valid:
        return f"Generated SQL was rejected for safety: {error}", []

    try:
        result = _supabase.rpc(
            "execute_readonly_query",
            {"query_text": sql_query.sql, "query_user_id": user_id},
        ).execute()

        rows = result.data if result.data else []

        if not rows:
            return f"Query executed successfully but returned no results.\n\nSQL: {sql_query.sql}\nExplanation: {sql_query.explanation}", []

        # Format as readable text for the LLM
        result_str = (
            f"Query: {sql_query.sql}\n"
            f"Explanation: {sql_query.explanation}\n"
            f"Results ({len(rows)} rows):\n\n"
            f"{json.dumps(rows, indent=2, default=str)}"
        )
        return result_str, []

    except Exception as e:
        logger.exception("Failed to execute SQL query")
        return f"Failed to execute query: {e}", []
