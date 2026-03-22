"""Tests for app.web_search — Tavily web search integration."""

from unittest.mock import patch, MagicMock

import httpx

from app.web_search import search_web


class TestSearchWeb:
    @patch("app.web_search.settings")
    @patch("app.web_search.httpx.post")
    def test_search_web_success(self, mock_post, mock_settings):
        """Successful Tavily response returns formatted results and sources."""
        mock_settings.web_search_api_key = "test-key"
        mock_settings.web_search_max_results = 3

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "answer": "Tokyo weather is sunny.",
            "results": [
                {
                    "title": "Tokyo Weather",
                    "url": "https://example.com/weather",
                    "content": "It is sunny in Tokyo today.",
                    "score": 0.95,
                },
            ],
        }
        mock_response.raise_for_status = MagicMock()
        mock_post.return_value = mock_response

        result_str, sources = search_web("weather in tokyo")
        assert "sunny" in result_str.lower() or "Tokyo" in result_str
        assert len(sources) == 1
        assert sources[0]["url"] == "https://example.com/weather"
        assert sources[0]["title"] == "Tokyo Weather"

    @patch("app.web_search.settings")
    def test_search_web_no_api_key(self, mock_settings):
        """Missing API key returns config error message."""
        mock_settings.web_search_api_key = ""

        result_str, sources = search_web("anything")
        assert "not configured" in result_str.lower()
        assert sources == []

    @patch("app.web_search.settings")
    @patch("app.web_search.httpx.post")
    def test_search_web_api_error(self, mock_post, mock_settings):
        """HTTP error returns graceful failure message."""
        mock_settings.web_search_api_key = "test-key"
        mock_settings.web_search_max_results = 5

        mock_response = MagicMock()
        mock_response.status_code = 500
        mock_response.raise_for_status.side_effect = httpx.HTTPStatusError(
            "Server error", request=MagicMock(), response=mock_response
        )
        mock_post.return_value = mock_response

        result_str, sources = search_web("test query")
        assert "failed" in result_str.lower()
        assert sources == []

    @patch("app.web_search.settings")
    @patch("app.web_search.httpx.post")
    def test_search_web_sources_format(self, mock_post, mock_settings):
        """Sources should contain url, title, content, similarity."""
        mock_settings.web_search_api_key = "test-key"
        mock_settings.web_search_max_results = 5

        mock_response = MagicMock()
        mock_response.json.return_value = {
            "results": [
                {
                    "title": "Result 1",
                    "url": "https://example.com/1",
                    "content": "Content about result 1 " * 20,
                    "score": 0.8,
                },
                {
                    "title": "Result 2",
                    "url": "https://example.com/2",
                    "content": "Content about result 2",
                    "score": 0.6,
                },
            ],
        }
        mock_response.raise_for_status = MagicMock()
        mock_post.return_value = mock_response

        result_str, sources = search_web("test")
        assert len(sources) == 2
        for s in sources:
            assert "url" in s
            assert "title" in s
            assert "content" in s
            assert "similarity" in s
        # Content should be truncated to 200 chars
        assert len(sources[0]["content"]) <= 200
