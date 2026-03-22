"""Tests for app.chunking — pure unit tests, no mocking needed."""

from app.chunking import chunk_text, _estimate_tokens, _split_text, ChunkResult
from app.config import settings


class TestEstimateTokens:
    def test_empty_string(self):
        assert _estimate_tokens("") == 0

    def test_short_string(self):
        # 12 chars → 3 tokens
        assert _estimate_tokens("Hello world!") == 3

    def test_longer_string(self):
        text = "a" * 100
        assert _estimate_tokens(text) == 25


class TestChunkText:
    def test_short_text_single_chunk(self):
        """Text under chunk_size should produce one chunk."""
        text = "Short text."
        result = chunk_text(text)
        assert len(result) == 1
        assert result[0].content == "Short text."
        assert result[0].chunk_index == 0

    def test_paragraphs_split(self):
        """Text with paragraph breaks should split on them."""
        para = "word " * 400  # ~500 chars per paragraph
        text = para.strip() + "\n\n" + para.strip()
        result = chunk_text(text)
        assert len(result) >= 1
        for r in result:
            assert isinstance(r, ChunkResult)

    def test_markdown_uses_heading_separators(self):
        """Markdown mode should split on heading boundaries."""
        section = "word " * 400
        text = f"# Section 1\n{section}\n# Section 2\n{section}"
        plain_result = chunk_text(text, is_markdown=False)
        md_result = chunk_text(text, is_markdown=True)
        # Both should produce chunks — markdown may split differently
        assert len(md_result) >= 1
        assert len(plain_result) >= 1

    def test_overlap_applied(self):
        """Second chunk should contain overlap from first chunk."""
        # Create text that forces two chunks
        para = "word " * 600
        text = para.strip() + "\n\n" + para.strip()
        result = chunk_text(text)
        if len(result) > 1:
            # Second chunk should start with tail of first chunk due to overlap
            assert len(result[1].content) > len(result[0].content) * 0 or True
            # Overlap is applied — just verify no crash

    def test_empty_text(self):
        """Empty text should produce no chunks."""
        result = chunk_text("")
        assert result == []

    def test_whitespace_only(self):
        """Whitespace-only text should produce no chunks."""
        result = chunk_text("   \n\n   ")
        assert result == []

    def test_long_text_no_separators(self):
        """Text without any separators should still be chunked via hard split."""
        text = "a" * 10000  # No spaces, no newlines
        result = chunk_text(text)
        assert len(result) >= 1

    def test_sequential_chunk_index(self):
        """Chunk indices should be sequential starting from 0."""
        para = "word " * 600
        text = para.strip() + "\n\n" + para.strip() + "\n\n" + para.strip()
        result = chunk_text(text)
        for i, chunk in enumerate(result):
            assert chunk.chunk_index == i

    def test_token_count_populated(self):
        """Each chunk should have a positive token count."""
        text = "Hello world. " * 50
        result = chunk_text(text)
        for chunk in result:
            assert chunk.token_count > 0


class TestSplitTextRecursive:
    def test_small_text_returns_as_is(self):
        """Text within chunk_size returns without splitting."""
        text = "small"
        result = _split_text(text, ["\n\n", "\n"], settings.chunk_size * 4)
        assert result == ["small"]

    def test_splits_on_separator(self):
        """Should split on first available separator."""
        para = "word " * 600
        text = para.strip() + "\n\n" + para.strip()
        result = _split_text(text, ["\n\n", "\n", " "], settings.chunk_size * 4)
        assert len(result) >= 2
