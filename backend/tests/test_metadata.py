"""Tests for app.metadata — LLM-driven metadata extraction."""

import json
from unittest.mock import patch, MagicMock

from app.metadata import extract_metadata, DocumentMetadata, METADATA_TRUNCATION_LIMIT


class TestDocumentMetadataModel:
    def test_defaults(self):
        """All fields should have sensible defaults."""
        meta = DocumentMetadata()
        assert meta.title == ""
        assert meta.author == ""
        assert meta.date == ""
        assert meta.document_type == ""
        assert meta.topics == []
        assert meta.language == ""
        assert meta.summary == ""

    def test_partial_population(self):
        """Model should accept partial data and fill defaults."""
        meta = DocumentMetadata(title="Report", language="English")
        assert meta.title == "Report"
        assert meta.author == ""
        assert meta.topics == []


class TestExtractMetadata:
    @patch("app.metadata._client")
    def test_happy_path(self, mock_client):
        """Should parse LLM JSON response into DocumentMetadata."""
        llm_response = {
            "title": "Quarterly Report",
            "author": "Alice",
            "date": "2025-01-15",
            "document_type": "report",
            "topics": ["finance", "Q1"],
            "language": "English",
            "summary": "A quarterly financial report.",
        }
        mock_msg = MagicMock()
        mock_msg.content = json.dumps(llm_response)
        mock_choice = MagicMock()
        mock_choice.message = mock_msg
        mock_resp = MagicMock()
        mock_resp.choices = [mock_choice]
        mock_client.chat.completions.create.return_value = mock_resp

        result = extract_metadata("Some document text here")

        assert isinstance(result, DocumentMetadata)
        assert result.title == "Quarterly Report"
        assert result.author == "Alice"
        assert result.topics == ["finance", "Q1"]
        assert result.language == "English"

    @patch("app.metadata._client")
    def test_truncates_long_text(self, mock_client):
        """Long text should be truncated to METADATA_TRUNCATION_LIMIT."""
        long_text = "x" * (METADATA_TRUNCATION_LIMIT + 5000)

        mock_msg = MagicMock()
        mock_msg.content = json.dumps({"title": "Test"})
        mock_choice = MagicMock()
        mock_choice.message = mock_msg
        mock_resp = MagicMock()
        mock_resp.choices = [mock_choice]
        mock_client.chat.completions.create.return_value = mock_resp

        extract_metadata(long_text)

        # Verify the text sent to LLM was truncated
        call_args = mock_client.chat.completions.create.call_args
        user_msg = call_args[1]["messages"][1]["content"]
        # The user message contains the prompt + truncated text
        # The truncated text portion should be METADATA_TRUNCATION_LIMIT chars
        assert len(user_msg) < len(long_text)

    @patch("app.metadata._client")
    def test_handles_partial_response(self, mock_client):
        """Missing fields in LLM response should get defaults."""
        # LLM returns only title and summary
        llm_response = {"title": "Just a title", "summary": "Brief"}
        mock_msg = MagicMock()
        mock_msg.content = json.dumps(llm_response)
        mock_choice = MagicMock()
        mock_choice.message = mock_msg
        mock_resp = MagicMock()
        mock_resp.choices = [mock_choice]
        mock_client.chat.completions.create.return_value = mock_resp

        result = extract_metadata("Some text")

        assert result.title == "Just a title"
        assert result.summary == "Brief"
        assert result.author == ""
        assert result.topics == []
        assert result.language == ""
