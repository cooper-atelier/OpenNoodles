"""Tests for app.routes.chat — thread and message endpoints."""

import json
import pytest
from unittest.mock import patch, MagicMock

from tests.conftest import make_supabase_response, TEST_USER_ID


class TestThreadEndpoints:
    @patch("app.routes.chat._supabase")
    async def test_list_threads(self, mock_sb, client, sample_thread):
        chain = MagicMock()
        chain.select.return_value = chain
        chain.eq.return_value = chain
        chain.order.return_value = chain
        chain.execute.return_value = make_supabase_response([sample_thread])
        mock_sb.table.return_value = chain

        resp = await client.get("/api/threads")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 1
        assert data[0]["id"] == "thread-1"

    @patch("app.routes.chat._supabase")
    async def test_create_thread(self, mock_sb, client, sample_thread):
        chain = MagicMock()
        chain.insert.return_value = chain
        chain.execute.return_value = make_supabase_response([sample_thread])
        mock_sb.table.return_value = chain

        resp = await client.post("/api/threads", json={"title": "Test Thread"})
        assert resp.status_code == 201
        assert resp.json()["id"] == "thread-1"

    @patch("app.routes.chat._supabase")
    async def test_update_thread(self, mock_sb, client, sample_thread):
        chain = MagicMock()
        chain.update.return_value = chain
        chain.eq.return_value = chain
        chain.execute.return_value = make_supabase_response([sample_thread])
        mock_sb.table.return_value = chain

        resp = await client.patch("/api/threads/thread-1", json={"title": "Updated"})
        assert resp.status_code == 200

    @patch("app.routes.chat._supabase")
    async def test_update_thread_not_found(self, mock_sb, client):
        chain = MagicMock()
        chain.update.return_value = chain
        chain.eq.return_value = chain
        chain.execute.return_value = make_supabase_response([])
        mock_sb.table.return_value = chain

        resp = await client.patch("/api/threads/missing", json={"title": "X"})
        assert resp.status_code == 404

    @patch("app.routes.chat._supabase")
    async def test_delete_thread(self, mock_sb, client):
        chain = MagicMock()
        chain.delete.return_value = chain
        chain.eq.return_value = chain
        chain.execute.return_value = make_supabase_response([])
        mock_sb.table.return_value = chain

        resp = await client.delete("/api/threads/thread-1")
        assert resp.status_code == 204


class TestMessageEndpoints:
    @patch("app.routes.chat._supabase")
    async def test_list_messages(self, mock_sb, client, sample_message):
        # First call: verify thread, second call: list messages
        thread_chain = MagicMock()
        thread_chain.select.return_value = thread_chain
        thread_chain.eq.return_value = thread_chain
        thread_chain.order.return_value = thread_chain
        thread_chain.execute.return_value = make_supabase_response([{"id": "thread-1"}])

        msg_chain = MagicMock()
        msg_chain.select.return_value = msg_chain
        msg_chain.eq.return_value = msg_chain
        msg_chain.order.return_value = msg_chain
        msg_chain.execute.return_value = make_supabase_response([sample_message])

        mock_sb.table.side_effect = lambda t: thread_chain if t == "threads" else msg_chain

        resp = await client.get("/api/threads/thread-1/messages")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 1

    @patch("app.routes.chat._supabase")
    async def test_list_messages_thread_not_found(self, mock_sb, client):
        chain = MagicMock()
        chain.select.return_value = chain
        chain.eq.return_value = chain
        chain.execute.return_value = make_supabase_response([])
        mock_sb.table.return_value = chain

        resp = await client.get("/api/threads/missing/messages")
        assert resp.status_code == 404

    @patch("app.routes.chat.generate_thread_title")
    @patch("app.routes.chat.stream_chat_with_tools")
    @patch("app.routes.chat._supabase")
    async def test_send_message_stream(self, mock_sb, mock_stream, mock_title, client):
        """Send message should return SSE stream."""
        # Thread chain — used for thread lookup and updates
        thread_chain = MagicMock()
        thread_chain.select.return_value = thread_chain
        thread_chain.insert.return_value = thread_chain
        thread_chain.update.return_value = thread_chain
        thread_chain.eq.return_value = thread_chain
        thread_chain.execute.return_value = make_supabase_response(
            [{"id": "thread-1", "title": "New Chat"}]
        )

        # Messages chain — insert returns nothing, select returns history
        msg_chain = MagicMock()
        msg_chain.select.return_value = msg_chain
        msg_chain.insert.return_value = msg_chain
        msg_chain.eq.return_value = msg_chain
        msg_chain.order.return_value = msg_chain
        msg_chain.limit.return_value = msg_chain
        msg_chain.execute.return_value = make_supabase_response(
            [{"role": "user", "content": "Hello"}]
        )

        mock_sb.table.side_effect = lambda t: thread_chain if t == "threads" else msg_chain

        # Stream yields tokens
        mock_stream.return_value = iter([
            {"type": "token", "content": "Hi"},
            {"type": "token", "content": " there"},
        ])
        mock_title.return_value = "Greeting"

        resp = await client.post(
            "/api/threads/thread-1/messages",
            json={"content": "Hello"},
        )
        assert resp.status_code == 200
        # SSE responses have text/event-stream content type
        assert "text/event-stream" in resp.headers.get("content-type", "")
