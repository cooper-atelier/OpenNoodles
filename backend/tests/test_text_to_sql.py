"""Tests for app.text_to_sql — SQL generation, validation, and execution."""

import json
from unittest.mock import patch, MagicMock

from app.text_to_sql import validate_sql, generate_sql, execute_structured_query, SQLQuery


class TestValidateSQL:
    def test_validate_sql_select(self):
        """Valid SELECT with $1 should pass."""
        is_valid, error = validate_sql("SELECT COUNT(*) FROM documents WHERE user_id = $1")
        assert is_valid is True
        assert error == ""

    def test_validate_sql_rejects_insert(self):
        """INSERT should be rejected."""
        is_valid, error = validate_sql("INSERT INTO documents (user_id) VALUES ($1)")
        assert is_valid is False
        assert "SELECT" in error or "INSERT" in error

    def test_validate_sql_rejects_delete(self):
        """DELETE should be rejected."""
        is_valid, error = validate_sql("DELETE FROM documents WHERE user_id = $1")
        assert is_valid is False

    def test_validate_sql_rejects_drop(self):
        """DROP should be rejected."""
        is_valid, error = validate_sql("DROP TABLE documents")
        assert is_valid is False

    def test_validate_sql_rejects_multi_statement(self):
        """Multiple statements should be rejected."""
        is_valid, error = validate_sql(
            "SELECT * FROM documents WHERE user_id = $1; DROP TABLE documents"
        )
        assert is_valid is False
        assert "single" in error.lower() or "Only" in error

    def test_validate_sql_requires_user_id(self):
        """Query without $1 should be rejected."""
        is_valid, error = validate_sql("SELECT COUNT(*) FROM documents")
        assert is_valid is False
        assert "$1" in error

    def test_validate_sql_rejects_pg_functions(self):
        """pg_sleep() and other pg_* functions should be rejected."""
        is_valid, error = validate_sql("SELECT pg_sleep(10) FROM documents WHERE user_id = $1")
        assert is_valid is False
        assert "pg_" in error.lower()

    def test_validate_sql_rejects_truncate(self):
        """TRUNCATE should be rejected via forbidden keywords."""
        is_valid, error = validate_sql("TRUNCATE documents")
        assert is_valid is False


class TestGenerateSQL:
    @patch("app.text_to_sql._client")
    def test_generate_sql_success(self, mock_client):
        """LLM returns valid SQL JSON."""
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = json.dumps({
            "sql": "SELECT COUNT(*) FROM documents WHERE user_id = $1",
            "explanation": "Counts user documents",
        })
        mock_client.chat.completions.create.return_value = mock_response

        result = generate_sql("How many documents do I have?")
        assert isinstance(result, SQLQuery)
        assert "SELECT" in result.sql
        assert "$1" in result.sql


class TestExecuteStructuredQuery:
    @patch("app.text_to_sql._supabase")
    @patch("app.text_to_sql.generate_sql")
    def test_execute_structured_query_success(self, mock_gen, mock_sb):
        """Full flow: generate → validate → execute."""
        mock_gen.return_value = SQLQuery(
            sql="SELECT COUNT(*) AS cnt FROM documents WHERE user_id = $1",
            explanation="Count documents",
        )
        mock_rpc_result = MagicMock()
        mock_rpc_result.data = [{"cnt": 5}]
        mock_sb.rpc.return_value.execute.return_value = mock_rpc_result

        result_str, sources = execute_structured_query(
            "How many documents?", "user-1"
        )
        assert "5" in result_str
        assert sources == []
        mock_sb.rpc.assert_called_once_with(
            "execute_readonly_query",
            {"query_text": "SELECT COUNT(*) AS cnt FROM documents WHERE user_id = $1", "query_user_id": "user-1"},
        )

    @patch("app.text_to_sql.generate_sql")
    def test_execute_structured_query_invalid_sql(self, mock_gen):
        """Invalid SQL should return error without hitting Supabase."""
        mock_gen.return_value = SQLQuery(
            sql="DELETE FROM documents WHERE user_id = $1",
            explanation="Delete docs",
        )
        result_str, sources = execute_structured_query(
            "Delete my docs", "user-1"
        )
        assert "rejected" in result_str.lower()
        assert sources == []
