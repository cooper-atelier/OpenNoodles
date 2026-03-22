"""Tests for app.llm — streaming chat completions and tool calling."""

from unittest.mock import patch, MagicMock

from app.tools import SYSTEM_PROMPT


def _make_stream_chunk(content=None, tool_calls=None, finish_reason=None):
    """Build a mock OpenAI streaming chunk."""
    chunk = MagicMock()
    choice = MagicMock()
    choice.delta.content = content
    choice.delta.tool_calls = tool_calls
    choice.finish_reason = finish_reason
    chunk.choices = [choice]
    return chunk


class TestStreamChatCompletion:
    @patch("app.llm._client")
    def test_stream_tokens(self, mock_client):
        chunks = [
            _make_stream_chunk(content="Hello"),
            _make_stream_chunk(content=" world"),
            _make_stream_chunk(finish_reason="stop"),
        ]
        mock_client.chat.completions.create.return_value = iter(chunks)

        from app.llm import stream_chat_completion
        tokens = list(stream_chat_completion([{"role": "user", "content": "hi"}]))
        assert tokens == ["Hello", " world"]

    @patch("app.llm._client")
    def test_skip_empty_deltas(self, mock_client):
        chunks = [
            _make_stream_chunk(content=None),
            _make_stream_chunk(content="Hi"),
            _make_stream_chunk(content=None, finish_reason="stop"),
        ]
        mock_client.chat.completions.create.return_value = iter(chunks)

        from app.llm import stream_chat_completion
        tokens = list(stream_chat_completion([{"role": "user", "content": "hi"}]))
        assert tokens == ["Hi"]


class TestStreamChatWithTools:
    @patch("app.llm._client")
    def test_no_tool_calls(self, mock_client):
        """When LLM returns content without tool calls, yield tokens and done."""
        chunks = [
            _make_stream_chunk(content="Hello"),
            _make_stream_chunk(finish_reason="stop"),
        ]
        mock_client.chat.completions.create.return_value = iter(chunks)

        from app.llm import stream_chat_with_tools
        events = list(stream_chat_with_tools([{"role": "user", "content": "hi"}]))
        token_events = [e for e in events if e["type"] == "token"]
        assert len(token_events) == 1
        assert token_events[0]["content"] == "Hello"

    @patch("app.llm.execute_tool")
    @patch("app.llm._client")
    def test_with_tool_call(self, mock_client, mock_execute):
        """When LLM requests a tool call, execute it and call LLM again."""
        # First call: LLM requests a tool call
        tc_delta = MagicMock()
        tc_delta.index = 0
        tc_delta.id = "call-1"
        tc_delta.function.name = "retrieve_documents"
        tc_delta.function.arguments = '{"query": "test"}'

        first_chunks = [
            _make_stream_chunk(tool_calls=[tc_delta]),
            _make_stream_chunk(finish_reason="tool_calls"),
        ]

        # Second call: LLM returns content after tool result
        second_chunks = [
            _make_stream_chunk(content="Based on docs..."),
            _make_stream_chunk(finish_reason="stop"),
        ]

        mock_client.chat.completions.create.side_effect = [
            iter(first_chunks),
            iter(second_chunks),
        ]
        mock_execute.return_value = ("doc content", [{"filename": "test.txt"}])

        from app.llm import stream_chat_with_tools
        events = list(stream_chat_with_tools(
            [{"role": "user", "content": "search"}], user_id="u1"
        ))
        types = [e["type"] for e in events]
        assert "tool_start" in types
        assert "tool_result" in types
        assert "token" in types

    @patch("app.llm._client")
    def test_system_prompt_prepended(self, mock_client):
        chunks = [_make_stream_chunk(finish_reason="stop")]
        mock_client.chat.completions.create.return_value = iter(chunks)

        from app.llm import stream_chat_with_tools
        list(stream_chat_with_tools([{"role": "user", "content": "hi"}]))

        call_kwargs = mock_client.chat.completions.create.call_args
        messages = call_kwargs[1]["messages"]
        assert messages[0]["role"] == "system"
        assert messages[0]["content"] == SYSTEM_PROMPT


class TestGenerateThreadTitle:
    @patch("app.llm._client")
    def test_returns_stripped_title(self, mock_client):
        mock_msg = MagicMock()
        mock_msg.content = "  Chat about AI  "
        mock_response = MagicMock()
        mock_response.choices = [MagicMock(message=mock_msg)]
        mock_client.chat.completions.create.return_value = mock_response

        from app.llm import generate_thread_title
        title = generate_thread_title("Tell me about AI")
        assert title == "Chat about AI"
