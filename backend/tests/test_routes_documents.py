"""Tests for app.routes.documents — document upload/list/get/delete."""

import pytest
from unittest.mock import patch, MagicMock

from tests.conftest import make_supabase_response, TEST_USER_ID


class TestUploadDocument:
    @patch("app.routes.documents._executor")
    @patch("app.routes.documents._supabase")
    async def test_upload_txt(self, mock_sb, mock_executor, client, sample_document):
        # First call: select (check existing) returns empty
        select_chain = MagicMock()
        select_chain.select.return_value = select_chain
        select_chain.eq.return_value = select_chain
        select_chain.execute.return_value = make_supabase_response([])

        # Second call: insert new doc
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
        assert resp.json()["filename"] == "test.txt"

    @patch("app.routes.documents._executor")
    @patch("app.routes.documents._supabase")
    async def test_upload_md(self, mock_sb, mock_executor, client, sample_document):
        doc = {**sample_document, "filename": "notes.md", "mime_type": "text/markdown"}

        select_chain = MagicMock()
        select_chain.select.return_value = select_chain
        select_chain.eq.return_value = select_chain
        select_chain.execute.return_value = make_supabase_response([])

        insert_chain = MagicMock()
        insert_chain.insert.return_value = insert_chain
        insert_chain.execute.return_value = make_supabase_response([doc])

        mock_sb.table.side_effect = [select_chain, insert_chain]
        mock_sb.storage.from_.return_value.upload.return_value = None

        resp = await client.post(
            "/api/documents/upload",
            files={"file": ("notes.md", b"# Hello", "text/markdown")},
        )
        assert resp.status_code == 201

    async def test_invalid_extension(self, client):
        resp = await client.post(
            "/api/documents/upload",
            files={"file": ("test.py", b"print('hi')", "text/plain")},
        )
        assert resp.status_code == 400
        assert "Supported formats" in resp.json()["detail"]

    @patch("app.routes.documents._executor")
    @patch("app.routes.documents._supabase")
    async def test_upload_pdf(self, mock_sb, mock_executor, client, sample_document):
        doc = {**sample_document, "filename": "report.pdf", "mime_type": "application/pdf"}

        select_chain = MagicMock()
        select_chain.select.return_value = select_chain
        select_chain.eq.return_value = select_chain
        select_chain.execute.return_value = make_supabase_response([])

        insert_chain = MagicMock()
        insert_chain.insert.return_value = insert_chain
        insert_chain.execute.return_value = make_supabase_response([doc])

        mock_sb.table.side_effect = [select_chain, insert_chain]
        mock_sb.storage.from_.return_value.upload.return_value = None

        resp = await client.post(
            "/api/documents/upload",
            files={"file": ("report.pdf", b"%PDF-fake", "application/pdf")},
        )
        assert resp.status_code == 201

    @patch("app.routes.documents._executor")
    @patch("app.routes.documents._supabase")
    async def test_upload_docx(self, mock_sb, mock_executor, client, sample_document):
        doc = {**sample_document, "filename": "doc.docx", "mime_type": "application/vnd.openxmlformats-officedocument.wordprocessingml.document"}

        select_chain = MagicMock()
        select_chain.select.return_value = select_chain
        select_chain.eq.return_value = select_chain
        select_chain.execute.return_value = make_supabase_response([])

        insert_chain = MagicMock()
        insert_chain.insert.return_value = insert_chain
        insert_chain.execute.return_value = make_supabase_response([doc])

        mock_sb.table.side_effect = [select_chain, insert_chain]
        mock_sb.storage.from_.return_value.upload.return_value = None

        resp = await client.post(
            "/api/documents/upload",
            files={"file": ("doc.docx", b"PK\x03\x04fake", "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        )
        assert resp.status_code == 201

    @patch("app.routes.documents._supabase")
    async def test_exceeds_size_limit(self, mock_sb, client):
        # 51MB file
        content = b"x" * (51 * 1024 * 1024)
        resp = await client.post(
            "/api/documents/upload",
            files={"file": ("big.txt", content, "text/plain")},
        )
        assert resp.status_code == 400
        assert "50MB" in resp.json()["detail"]


class TestDocumentEndpoints:
    @patch("app.routes.documents._supabase")
    async def test_list_documents(self, mock_sb, client, sample_document):
        chain = MagicMock()
        chain.select.return_value = chain
        chain.eq.return_value = chain
        chain.order.return_value = chain
        chain.execute.return_value = make_supabase_response([sample_document])
        mock_sb.table.return_value = chain

        resp = await client.get("/api/documents")
        assert resp.status_code == 200
        assert len(resp.json()) == 1

    @patch("app.routes.documents._supabase")
    async def test_get_document(self, mock_sb, client, sample_document):
        chain = MagicMock()
        chain.select.return_value = chain
        chain.eq.return_value = chain
        chain.execute.return_value = make_supabase_response([sample_document])
        mock_sb.table.return_value = chain

        resp = await client.get("/api/documents/doc-1")
        assert resp.status_code == 200
        assert resp.json()["id"] == "doc-1"

    @patch("app.routes.documents._supabase")
    async def test_get_document_not_found(self, mock_sb, client):
        chain = MagicMock()
        chain.select.return_value = chain
        chain.eq.return_value = chain
        chain.execute.return_value = make_supabase_response([])
        mock_sb.table.return_value = chain

        resp = await client.get("/api/documents/missing")
        assert resp.status_code == 404

    @patch("app.routes.documents._supabase")
    async def test_delete_document(self, mock_sb, client, sample_document):
        chain = MagicMock()
        chain.select.return_value = chain
        chain.delete.return_value = chain
        chain.eq.return_value = chain
        chain.execute.return_value = make_supabase_response([sample_document])
        mock_sb.table.return_value = chain
        mock_sb.storage.from_.return_value.remove.return_value = None

        resp = await client.delete("/api/documents/doc-1")
        assert resp.status_code == 204

    @patch("app.routes.documents._supabase")
    async def test_delete_document_not_found(self, mock_sb, client):
        chain = MagicMock()
        chain.select.return_value = chain
        chain.eq.return_value = chain
        chain.execute.return_value = make_supabase_response([])
        mock_sb.table.return_value = chain

        resp = await client.delete("/api/documents/missing")
        assert resp.status_code == 404
