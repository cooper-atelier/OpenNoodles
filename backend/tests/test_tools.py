"""Tests for app.tools — tool definitions and execution."""

import json
from unittest.mock import patch, MagicMock

from app.tools import execute_tool, TOOLS, SYSTEM_PROMPT, get_tools
from app.tools import RETRIEVE_TOOL, QUERY_STRUCTURED_DATA_TOOL, WEB_SEARCH_TOOL
from app.retrieval import RetrievalResult


class TestToolDefinitions:
    def test_tools_list_format(self):
        """TOOLS should be a list of OpenAI-format tool definitions."""
        assert isinstance(TOOLS, list)
        assert len(TOOLS) >= 1
        for tool in TOOLS:
            assert tool["type"] == "function"
            assert "name" in tool["function"]
            assert "parameters" in tool["function"]

    def test_system_prompt_content(self):
        """SYSTEM_PROMPT should mention OpenNoodles and tool usage."""
        assert "OpenNoodles" in SYSTEM_PROMPT
        assert "retrieve_documents" in SYSTEM_PROMPT

    def test_tools_list_includes_all_three(self):
        """get_tools() should return all three tools when enabled."""
        tools = get_tools()
        names = [t["function"]["name"] for t in tools]
        assert "retrieve_documents" in names
        assert "query_structured_data" in names
        assert "web_search" in names

    def test_system_prompt_mentions_all_tools(self):
        """System prompt should mention all three tools."""
        assert "retrieve_documents" in SYSTEM_PROMPT
        assert "query_structured_data" in SYSTEM_PROMPT
        assert "web_search" in SYSTEM_PROMPT

    @patch("app.tools.settings")
    def test_get_tools_respects_config(self, mock_settings):
        """Disabled tools should be excluded from the list."""
        mock_settings.text_to_sql_enabled = False
        mock_settings.web_search_enabled = False
        tools = get_tools()
        names = [t["function"]["name"] for t in tools]
        assert "retrieve_documents" in names
        assert "query_structured_data" not in names
        assert "web_search" not in names


class TestExecuteTool:
    @patch("app.tools.retrieve_documents")
    def test_retrieve_with_results(self, mock_retrieve):
        mock_retrieve.return_value = [
            RetrievalResult(
                chunk_id="c1", document_id="d1", content="Hello world",
                chunk_index=0, similarity=0.95, filename="test.txt",
            ),
        ]
        result_str, sources = execute_tool(
            "retrieve_documents", json.dumps({"query": "hello"}), "user-1"
        )
        assert "Hello world" in result_str
        assert len(sources) == 1
        assert sources[0]["filename"] == "test.txt"

    @patch("app.tools.retrieve_documents")
    def test_retrieve_no_results(self, mock_retrieve):
        mock_retrieve.return_value = []
        result_str, sources = execute_tool(
            "retrieve_documents", json.dumps({"query": "nothing"}), "user-1"
        )
        assert "No relevant documents found" in result_str
        assert sources == []

    def test_unknown_tool(self):
        result_str, sources = execute_tool(
            "unknown_tool", json.dumps({}), "user-1"
        )
        assert "Unknown tool" in result_str
        assert sources == []

    def test_invalid_json_raises(self):
        """Invalid JSON arguments should raise."""
        import pytest
        with pytest.raises(json.JSONDecodeError):
            execute_tool("retrieve_documents", "not-json", "user-1")

    @patch("app.tools.retrieve_documents")
    def test_retrieve_with_metadata_filters(self, mock_retrieve):
        """execute_tool should pass metadata_filters to retrieve_documents."""
        mock_retrieve.return_value = [
            RetrievalResult(
                chunk_id="c1", document_id="d1", content="Report data",
                chunk_index=0, similarity=0.92, filename="report.txt",
            ),
        ]
        args = json.dumps({
            "query": "quarterly results",
            "metadata_filters": {"document_type": "report"},
        })
        result_str, sources = execute_tool("retrieve_documents", args, "user-1")

        mock_retrieve.assert_called_once_with(
            query="quarterly results",
            user_id="user-1",
            metadata_filters={"document_type": "report"},
        )
        assert "Report data" in result_str
        assert len(sources) == 1

    @patch("app.text_to_sql.execute_structured_query")
    def test_execute_tool_query_structured_data(self, mock_exec):
        """query_structured_data tool delegates to text_to_sql module."""
        mock_exec.return_value = ("Results: 5 documents", [])
        result_str, sources = execute_tool(
            "query_structured_data",
            json.dumps({"query": "How many documents?"}),
            "user-1",
        )
        assert "5 documents" in result_str
        mock_exec.assert_called_once_with(query="How many documents?", user_id="user-1")

    @patch("app.web_search.search_web")
    def test_execute_tool_web_search(self, mock_search):
        """web_search tool delegates to web_search module."""
        mock_search.return_value = ("Tokyo weather is sunny.", [{"url": "https://example.com"}])
        result_str, sources = execute_tool(
            "web_search",
            json.dumps({"query": "weather in tokyo"}),
            "user-1",
        )
        assert "sunny" in result_str
        assert len(sources) == 1
        mock_search.assert_called_once_with(query="weather in tokyo")
