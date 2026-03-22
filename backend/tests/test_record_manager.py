"""Tests for Record Manager — upload dedup and ingestion hash comparison."""

import hashlib
from unittest.mock import patch, MagicMock

from tests.conftest import make_supabase_response, TEST_USER_ID
from app.chunking import ChunkResult


# ── Upload Route Tests ──────────────────────────────────────────────────────

class TestReuploadDedup:
    @patch("app.routes.documents._executor")
    @patch("app.routes.documents._supabase")
    async def test_reupload_same_filename_reuses_record(self, mock_sb, mock_executor, client, sample_document):
        """Re-uploading a file with the same name should update the existing record, not create a new one."""
        existing_doc = {**sample_document, "status": "queued"}

        # First call: select finds existing doc; Second call: update returns updated doc
        select_chain = MagicMock()
        select_chain.select.return_value = select_chain
        select_chain.eq.return_value = select_chain
        select_chain.execute.return_value = make_supabase_response([existing_doc])

        update_chain = MagicMock()
        update_chain.update.return_value = update_chain
        update_chain.eq.return_value = update_chain
        update_chain.execute.return_value = make_supabase_response([existing_doc])

        mock_sb.table.side_effect = [select_chain, update_chain]
        mock_sb.storage.from_.return_value.update.return_value = None

        resp = await client.post(
            "/api/documents/upload",
            files={"file": ("test.txt", b"Updated content", "text/plain")},
        )
        assert resp.status_code == 201
        # Should use storage.update, not storage.upload
        mock_sb.storage.from_.return_value.update.assert_called_once()
        mock_sb.storage.from_.return_value.upload.assert_not_called()

    @patch("app.routes.documents._executor")
    @patch("app.routes.documents._supabase")
    async def test_first_upload_creates_new_record(self, mock_sb, mock_executor, client, sample_document):
        """First upload of a filename should insert a new record."""
        # select returns empty (no existing doc)
        select_chain = MagicMock()
        select_chain.select.return_value = select_chain
        select_chain.eq.return_value = select_chain
        select_chain.execute.return_value = make_supabase_response([])

        insert_chain = MagicMock()
        insert_chain.insert.return_value = insert_chain
        insert_chain.execute.return_value = make_supabase_response([sample_document])

        mock_sb.table.side_effect = [select_chain, insert_chain]
        mock_sb.storage.from_.return_value.upload.return_value = None

        resp = await client.post(
            "/api/documents/upload",
            files={"file": ("test.txt", b"Hello world", "text/plain")},
        )
        assert resp.status_code == 201
        # Should use storage.upload, not storage.update
        mock_sb.storage.from_.return_value.upload.assert_called_once()
        mock_sb.storage.from_.return_value.update.assert_not_called()


# ── Ingestion Pipeline Tests ────────────────────────────────────────────────

def _make_ingestion_chain(doc_data):
    """Create a mock chain for ingestion pipeline tests."""
    chain = MagicMock()
    chain.select.return_value = chain
    chain.insert.return_value = chain
    chain.update.return_value = chain
    chain.delete.return_value = chain
    chain.eq.return_value = chain
    chain.single.return_value = chain
    chain.execute.return_value.data = doc_data
    return chain


class TestIngestionDedup:
    @patch("app.ingestion.generate_embeddings")
    @patch("app.ingestion.chunk_text")
    @patch("app.ingestion._supabase")
    def test_unchanged_content_skips_processing(self, mock_sb, mock_chunk, mock_embed):
        """When content hash matches stored hash, skip processing entirely."""
        content = b"Hello world content"
        content_hash = hashlib.sha256(content).hexdigest()

        chain = _make_ingestion_chain({
            "id": "doc-1",
            "storage_path": "user/file.txt",
            "filename": "notes.txt",
            "content_hash": content_hash,
        })
        mock_sb.table.return_value = chain
        mock_sb.storage.from_.return_value.download.return_value = content

        from app.ingestion import process_document
        process_document("doc-1", "user-1")

        # Should NOT chunk or embed
        mock_chunk.assert_not_called()
        mock_embed.assert_not_called()

        # Should update status to "skipped"
        update_calls = chain.update.call_args_list
        statuses = [c[0][0].get("status") for c in update_calls if "status" in c[0][0]]
        assert "skipped" in statuses

    @patch("app.ingestion.generate_embeddings")
    @patch("app.ingestion.chunk_text")
    @patch("app.ingestion._supabase")
    def test_changed_content_deletes_old_chunks_and_reprocesses(self, mock_sb, mock_chunk, mock_embed):
        """When content hash differs, delete old chunks and run full pipeline."""
        old_hash = hashlib.sha256(b"old content").hexdigest()

        chain = _make_ingestion_chain({
            "id": "doc-1",
            "storage_path": "user/file.txt",
            "filename": "notes.txt",
            "content_hash": old_hash,
        })
        mock_sb.table.return_value = chain
        mock_sb.storage.from_.return_value.download.return_value = b"new content"

        mock_chunk.return_value = [
            ChunkResult(content="new content", chunk_index=0, token_count=3),
        ]
        mock_embed.return_value = [[0.1] * 1536]

        from app.ingestion import process_document
        process_document("doc-1", "user-1")

        # Should chunk and embed
        mock_chunk.assert_called_once()
        mock_embed.assert_called_once()

        # Should delete old chunks
        chain.delete.assert_called()

        # Should end with status "complete"
        update_calls = chain.update.call_args_list
        statuses = [c[0][0].get("status") for c in update_calls if "status" in c[0][0]]
        assert "complete" in statuses

    @patch("app.ingestion.generate_embeddings")
    @patch("app.ingestion.chunk_text")
    @patch("app.ingestion._supabase")
    def test_first_upload_no_hash_runs_full_pipeline(self, mock_sb, mock_chunk, mock_embed):
        """When no stored hash exists (first upload), run full pipeline."""
        chain = _make_ingestion_chain({
            "id": "doc-1",
            "storage_path": "user/file.txt",
            "filename": "notes.txt",
            "content_hash": None,
        })
        mock_sb.table.return_value = chain
        mock_sb.storage.from_.return_value.download.return_value = b"Hello world"

        mock_chunk.return_value = [
            ChunkResult(content="Hello world", chunk_index=0, token_count=3),
        ]
        mock_embed.return_value = [[0.1] * 1536]

        from app.ingestion import process_document
        process_document("doc-1", "user-1")

        # Full pipeline should run
        mock_chunk.assert_called_once()
        mock_embed.assert_called_once()
        chain.insert.assert_called()

    @patch("app.ingestion.generate_embeddings")
    @patch("app.ingestion.chunk_text")
    @patch("app.ingestion._supabase")
    def test_changed_content_stores_previous_hash(self, mock_sb, mock_chunk, mock_embed):
        """When content changes, old hash should be written to previous_hash column."""
        old_hash = hashlib.sha256(b"old content").hexdigest()

        chain = _make_ingestion_chain({
            "id": "doc-1",
            "storage_path": "user/file.txt",
            "filename": "notes.txt",
            "content_hash": old_hash,
        })
        mock_sb.table.return_value = chain
        mock_sb.storage.from_.return_value.download.return_value = b"new content"

        mock_chunk.return_value = [
            ChunkResult(content="new content", chunk_index=0, token_count=3),
        ]
        mock_embed.return_value = [[0.1] * 1536]

        from app.ingestion import process_document
        process_document("doc-1", "user-1")

        # Should store old hash as previous_hash
        update_calls = chain.update.call_args_list
        previous_hash_updates = [
            c[0][0] for c in update_calls if "previous_hash" in c[0][0]
        ]
        assert len(previous_hash_updates) >= 1
        assert previous_hash_updates[0]["previous_hash"] == old_hash
