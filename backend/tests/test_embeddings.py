"""Tests for app.embeddings — embedding generation."""

from unittest.mock import patch, MagicMock

from app.config import settings


class TestGenerateEmbeddings:
    @patch("app.embeddings._embed_client")
    def test_single_text(self, mock_client):
        mock_item = MagicMock()
        mock_item.embedding = [0.1, 0.2, 0.3]
        mock_client.embeddings.create.return_value = MagicMock(data=[mock_item])

        from app.embeddings import generate_embeddings
        result = generate_embeddings(["hello"])
        assert result == [[0.1, 0.2, 0.3]]
        mock_client.embeddings.create.assert_called_once()

    @patch("app.embeddings._embed_client")
    def test_batch_texts(self, mock_client):
        items = []
        for i in range(3):
            item = MagicMock()
            item.embedding = [float(i)] * 3
            items.append(item)
        mock_client.embeddings.create.return_value = MagicMock(data=items)

        from app.embeddings import generate_embeddings
        result = generate_embeddings(["a", "b", "c"])
        assert len(result) == 3

    @patch("app.embeddings._embed_client")
    def test_uses_configured_model(self, mock_client):
        mock_client.embeddings.create.return_value = MagicMock(data=[])

        from app.embeddings import generate_embeddings
        generate_embeddings([])
        call_kwargs = mock_client.embeddings.create.call_args
        assert call_kwargs[1]["model"] == settings.embedding_model
