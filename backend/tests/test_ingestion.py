"""Tests for app.ingestion — document processing pipeline."""

from unittest.mock import patch, MagicMock, call

from tests.conftest import make_supabase_response
from app.chunking import ChunkResult
from app.metadata import DocumentMetadata


class TestProcessDocument:
    @patch("app.ingestion.generate_embeddings")
    @patch("app.ingestion.chunk_text")
    @patch("app.ingestion._supabase")
    def test_happy_path(self, mock_sb, mock_chunk, mock_embed):
        """Full pipeline: download → chunk → embed → store → complete."""
        # Setup table chain
        chain = MagicMock()
        chain.select.return_value = chain
        chain.insert.return_value = chain
        chain.update.return_value = chain
        chain.eq.return_value = chain
        chain.single.return_value = chain
        chain.execute.return_value = make_supabase_response({
            "id": "doc-1",
            "storage_path": "user/file.txt",
            "filename": "notes.txt",
        })
        # For single(), .data is a dict not a list
        chain.execute.return_value.data = {
            "id": "doc-1",
            "storage_path": "user/file.txt",
            "filename": "notes.txt",
        }
        mock_sb.table.return_value = chain

        # Storage download
        mock_sb.storage.from_.return_value.download.return_value = b"Hello world content"

        # Chunking
        mock_chunk.return_value = [
            ChunkResult(content="Hello world", chunk_index=0, token_count=3),
        ]

        # Embedding
        mock_embed.return_value = [[0.1] * 1536]

        from app.ingestion import process_document
        process_document("doc-1", "user-1")

        # Verify embeddings were generated
        mock_embed.assert_called_once()
        # Verify chunks were inserted
        chain.insert.assert_called()

    @patch("app.ingestion.generate_embeddings")
    @patch("app.ingestion.chunk_text")
    @patch("app.ingestion._supabase")
    def test_empty_file(self, mock_sb, mock_chunk, mock_embed):
        """Empty file produces no chunks, status set to complete."""
        chain = MagicMock()
        chain.select.return_value = chain
        chain.update.return_value = chain
        chain.eq.return_value = chain
        chain.single.return_value = chain
        chain.execute.return_value.data = {
            "id": "doc-1",
            "storage_path": "user/file.txt",
            "filename": "empty.txt",
        }
        mock_sb.table.return_value = chain
        mock_sb.storage.from_.return_value.download.return_value = b""
        mock_chunk.return_value = []

        from app.ingestion import process_document
        process_document("doc-1", "user-1")

        # Embeddings should not be called for empty file
        mock_embed.assert_not_called()

    @patch("app.ingestion.generate_embeddings")
    @patch("app.ingestion.chunk_text")
    @patch("app.ingestion._supabase")
    def test_markdown_detection(self, mock_sb, mock_chunk, mock_embed):
        """Files ending in .md should be chunked with is_markdown=True."""
        chain = MagicMock()
        chain.select.return_value = chain
        chain.update.return_value = chain
        chain.eq.return_value = chain
        chain.single.return_value = chain
        chain.execute.return_value.data = {
            "id": "doc-1",
            "storage_path": "user/file.md",
            "filename": "README.md",
        }
        mock_sb.table.return_value = chain
        mock_sb.storage.from_.return_value.download.return_value = b"# Heading\nContent"
        mock_chunk.return_value = []

        from app.ingestion import process_document
        process_document("doc-1", "user-1")

        mock_chunk.assert_called_once()
        _, kwargs = mock_chunk.call_args
        assert kwargs.get("is_markdown") is True

    @patch("app.ingestion.generate_embeddings")
    @patch("app.ingestion.chunk_text")
    @patch("app.ingestion._supabase")
    def test_error_handling(self, mock_sb, mock_chunk, mock_embed):
        """Errors during processing should set status to 'error'."""
        chain = MagicMock()
        chain.select.return_value = chain
        chain.update.return_value = chain
        chain.eq.return_value = chain
        chain.single.return_value = chain
        chain.execute.return_value.data = {
            "id": "doc-1",
            "storage_path": "user/file.txt",
            "filename": "bad.txt",
        }
        mock_sb.table.return_value = chain
        mock_sb.storage.from_.return_value.download.side_effect = Exception("download failed")

        from app.ingestion import process_document
        process_document("doc-1", "user-1")

        # Should have called update with error status
        update_calls = [c for c in chain.update.call_args_list]
        # The last update should be setting error status
        last_update_arg = update_calls[-1][0][0]
        assert last_update_arg["status"] == "error"

    @patch("app.ingestion.generate_embeddings")
    @patch("app.ingestion.chunk_text")
    @patch("app.ingestion._supabase")
    def test_embedding_batching(self, mock_sb, mock_chunk, mock_embed):
        """75 chunks should produce 2 embedding batches (50 + 25)."""
        chain = MagicMock()
        chain.select.return_value = chain
        chain.insert.return_value = chain
        chain.update.return_value = chain
        chain.eq.return_value = chain
        chain.single.return_value = chain
        chain.execute.return_value.data = {
            "id": "doc-1",
            "storage_path": "user/file.txt",
            "filename": "big.txt",
        }
        mock_sb.table.return_value = chain
        mock_sb.storage.from_.return_value.download.return_value = b"lots of content"

        # 75 chunks
        chunks = [
            ChunkResult(content=f"chunk {i}", chunk_index=i, token_count=5)
            for i in range(75)
        ]
        mock_chunk.return_value = chunks
        mock_embed.return_value = [[0.1] * 1536] * 50  # first batch

        # Make embed return correct size for each batch
        def embed_side_effect(texts):
            return [[0.1] * 1536] * len(texts)
        mock_embed.side_effect = embed_side_effect

        from app.ingestion import process_document
        process_document("doc-1", "user-1")

        assert mock_embed.call_count == 2
        # First batch: 50, second batch: 25
        assert len(mock_embed.call_args_list[0][0][0]) == 50
        assert len(mock_embed.call_args_list[1][0][0]) == 25

    @patch("app.ingestion.extract_metadata")
    @patch("app.ingestion.generate_embeddings")
    @patch("app.ingestion.chunk_text")
    @patch("app.ingestion._supabase")
    def test_metadata_extraction_integrated(self, mock_sb, mock_chunk, mock_embed, mock_extract):
        """Metadata extraction should be called during ingestion and stored."""
        chain = MagicMock()
        chain.select.return_value = chain
        chain.insert.return_value = chain
        chain.update.return_value = chain
        chain.eq.return_value = chain
        chain.single.return_value = chain
        chain.execute.return_value.data = {
            "id": "doc-1",
            "storage_path": "user/file.txt",
            "filename": "notes.txt",
        }
        mock_sb.table.return_value = chain
        mock_sb.storage.from_.return_value.download.return_value = b"Hello world content"

        mock_chunk.return_value = [
            ChunkResult(content="Hello world", chunk_index=0, token_count=3),
        ]
        mock_embed.return_value = [[0.1] * 1536]

        meta = DocumentMetadata(title="Notes", language="English")
        mock_extract.return_value = meta

        from app.ingestion import process_document
        process_document("doc-1", "user-1")

        mock_extract.assert_called_once()
        # Verify metadata was stored via update
        update_calls = chain.update.call_args_list
        metadata_updates = [c for c in update_calls if "metadata" in c[0][0]]
        assert len(metadata_updates) >= 1

    @patch("app.ingestion.extract_metadata")
    @patch("app.ingestion.generate_embeddings")
    @patch("app.ingestion.chunk_text")
    @patch("app.ingestion._supabase")
    def test_metadata_extraction_failure_doesnt_block(self, mock_sb, mock_chunk, mock_embed, mock_extract):
        """Ingestion should complete even if metadata extraction fails."""
        chain = MagicMock()
        chain.select.return_value = chain
        chain.insert.return_value = chain
        chain.update.return_value = chain
        chain.eq.return_value = chain
        chain.single.return_value = chain
        chain.execute.return_value.data = {
            "id": "doc-1",
            "storage_path": "user/file.txt",
            "filename": "notes.txt",
        }
        mock_sb.table.return_value = chain
        mock_sb.storage.from_.return_value.download.return_value = b"Hello world content"

        mock_chunk.return_value = [
            ChunkResult(content="Hello world", chunk_index=0, token_count=3),
        ]
        mock_embed.return_value = [[0.1] * 1536]

        # Metadata extraction raises an exception
        mock_extract.side_effect = Exception("LLM timeout")

        from app.ingestion import process_document
        process_document("doc-1", "user-1")

        # Ingestion should still complete — embeddings generated and chunks inserted
        mock_embed.assert_called_once()
        chain.insert.assert_called()

    @patch("app.ingestion.parse_document")
    @patch("app.ingestion.generate_embeddings")
    @patch("app.ingestion.chunk_text")
    @patch("app.ingestion._supabase")
    def test_uses_parse_document(self, mock_sb, mock_chunk, mock_embed, mock_parse):
        """Ingestion should call parse_document instead of raw decode."""
        chain = MagicMock()
        chain.select.return_value = chain
        chain.insert.return_value = chain
        chain.update.return_value = chain
        chain.eq.return_value = chain
        chain.single.return_value = chain
        chain.execute.return_value.data = {
            "id": "doc-1",
            "storage_path": "user/file.pdf",
            "filename": "report.pdf",
        }
        mock_sb.table.return_value = chain
        mock_sb.storage.from_.return_value.download.return_value = b"%PDF-fake"

        mock_parse.return_value = "# Parsed PDF content"
        mock_chunk.return_value = [
            ChunkResult(content="Parsed PDF content", chunk_index=0, token_count=3),
        ]
        mock_embed.return_value = [[0.1] * 1536]

        from app.ingestion import process_document
        process_document("doc-1", "user-1")

        mock_parse.assert_called_once_with(b"%PDF-fake", "report.pdf")

    @patch("app.ingestion.parse_document")
    @patch("app.ingestion.generate_embeddings")
    @patch("app.ingestion.chunk_text")
    @patch("app.ingestion._supabase")
    def test_pdf_uses_markdown_chunking(self, mock_sb, mock_chunk, mock_embed, mock_parse):
        """PDF files should be chunked with is_markdown=True (docling outputs markdown)."""
        chain = MagicMock()
        chain.select.return_value = chain
        chain.insert.return_value = chain
        chain.update.return_value = chain
        chain.eq.return_value = chain
        chain.single.return_value = chain
        chain.execute.return_value.data = {
            "id": "doc-1",
            "storage_path": "user/file.pdf",
            "filename": "report.pdf",
        }
        mock_sb.table.return_value = chain
        mock_sb.storage.from_.return_value.download.return_value = b"%PDF-fake"

        mock_parse.return_value = "# PDF heading\nSome content"
        mock_chunk.return_value = []

        from app.ingestion import process_document
        process_document("doc-1", "user-1")

        mock_chunk.assert_called_once()
        _, kwargs = mock_chunk.call_args
        assert kwargs.get("is_markdown") is True
