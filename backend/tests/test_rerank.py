"""Tests for app.rerank — LLM-based chunk reranking."""

from unittest.mock import patch, MagicMock


class TestRerankChunks:
    @patch("app.rerank._client")
    def test_rerank_chunks_success(self, mock_client):
        """Should parse LLM response and return sorted ChunkRelevance list."""
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = (
            '{"scores": [{"chunk_id": "c1", "relevance_score": 0.3}, '
            '{"chunk_id": "c2", "relevance_score": 0.9}]}'
        )
        mock_client.chat.completions.create.return_value = mock_response

        from app.rerank import rerank_chunks
        chunks = [
            {"chunk_id": "c1", "content": "hello"},
            {"chunk_id": "c2", "content": "world"},
        ]
        result = rerank_chunks("test query", chunks)

        assert len(result) == 2
        assert result[0].chunk_id == "c2"
        assert result[0].relevance_score == 0.9
        assert result[1].chunk_id == "c1"
        assert result[1].relevance_score == 0.3

    def test_rerank_empty_input(self):
        """Should return empty list for empty input."""
        from app.rerank import rerank_chunks
        result = rerank_chunks("test", [])
        assert result == []

    @patch("app.rerank._client")
    def test_rerank_uses_correct_model(self, mock_client):
        """Should use rerank_model setting when configured."""
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = '{"scores": []}'
        mock_client.chat.completions.create.return_value = mock_response

        from app.rerank import rerank_chunks
        chunks = [{"chunk_id": "c1", "content": "hello"}]

        with patch("app.config.settings.rerank_model", "custom-rerank-model"):
            rerank_chunks("test", chunks)

        call_kwargs = mock_client.chat.completions.create.call_args[1]
        assert call_kwargs["model"] == "custom-rerank-model"
