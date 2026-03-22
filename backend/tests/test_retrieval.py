"""Tests for app.retrieval — vector similarity + hybrid search."""

from unittest.mock import patch, MagicMock

from tests.conftest import make_supabase_response
from app.retrieval import rrf_fuse


class TestRetrieveDocuments:
    @patch("app.retrieval.generate_embeddings")
    @patch("app.retrieval._supabase")
    def test_with_matches(self, mock_sb, mock_embed):
        mock_embed.return_value = [[0.1] * 1536]

        # RPC returns matching chunks
        rpc_chain = MagicMock()
        rpc_chain.execute.return_value = make_supabase_response([
            {"id": "c1", "document_id": "d1", "content": "hello", "chunk_index": 0, "similarity": 0.9},
        ])
        mock_sb.rpc.return_value = rpc_chain

        # Table query for filenames
        table_chain = MagicMock()
        table_chain.select.return_value = table_chain
        table_chain.in_.return_value = table_chain
        table_chain.execute.return_value = make_supabase_response([
            {"id": "d1", "filename": "test.txt"},
        ])
        mock_sb.table.return_value = table_chain

        from app.retrieval import retrieve_documents
        results = retrieve_documents("hello", "user-1")
        assert len(results) == 1
        assert results[0].filename == "test.txt"
        assert results[0].similarity == 0.9

    @patch("app.retrieval.generate_embeddings")
    @patch("app.retrieval._supabase")
    def test_no_matches(self, mock_sb, mock_embed):
        mock_embed.return_value = [[0.1] * 1536]
        rpc_chain = MagicMock()
        rpc_chain.execute.return_value = make_supabase_response([])
        mock_sb.rpc.return_value = rpc_chain

        from app.retrieval import retrieve_documents
        results = retrieve_documents("nothing", "user-1")
        assert results == []

    @patch("app.retrieval.generate_embeddings")
    @patch("app.retrieval._supabase")
    def test_default_top_k(self, mock_sb, mock_embed):
        mock_embed.return_value = [[0.1] * 1536]
        rpc_chain = MagicMock()
        rpc_chain.execute.return_value = make_supabase_response([])
        mock_sb.rpc.return_value = rpc_chain

        from app.retrieval import retrieve_documents
        from app.config import settings
        with patch("app.config.settings.hybrid_search_enabled", False):
            retrieve_documents("test", "user-1")
        call_args = mock_sb.rpc.call_args[0]
        assert call_args[1]["match_count"] == settings.retrieval_top_k

    @patch("app.retrieval.generate_embeddings")
    @patch("app.retrieval._supabase")
    def test_custom_top_k(self, mock_sb, mock_embed):
        mock_embed.return_value = [[0.1] * 1536]
        rpc_chain = MagicMock()
        rpc_chain.execute.return_value = make_supabase_response([])
        mock_sb.rpc.return_value = rpc_chain

        from app.retrieval import retrieve_documents
        with patch("app.config.settings.hybrid_search_enabled", False):
            retrieve_documents("test", "user-1", top_k=5)
        call_args = mock_sb.rpc.call_args[0]
        assert call_args[1]["match_count"] == 5

    @patch("app.retrieval.generate_embeddings")
    @patch("app.retrieval._supabase")
    def test_threshold_passed(self, mock_sb, mock_embed):
        mock_embed.return_value = [[0.1] * 1536]
        rpc_chain = MagicMock()
        rpc_chain.execute.return_value = make_supabase_response([])
        mock_sb.rpc.return_value = rpc_chain

        from app.retrieval import retrieve_documents
        from app.config import settings
        with patch("app.config.settings.hybrid_search_enabled", False):
            retrieve_documents("test", "user-1")
        call_args = mock_sb.rpc.call_args[0]
        assert call_args[1]["match_threshold"] == settings.retrieval_threshold

    @patch("app.retrieval.generate_embeddings")
    @patch("app.retrieval._supabase")
    def test_retrieve_with_metadata_filters(self, mock_sb, mock_embed):
        """Should pre-filter documents by metadata and pass IDs to match_chunks."""
        mock_embed.return_value = [[0.1] * 1536]

        # Two table() calls: first for metadata filter, second for filenames
        filter_chain = MagicMock()
        filter_chain.select.return_value = filter_chain
        filter_chain.eq.return_value = filter_chain
        filter_chain.contains.return_value = filter_chain
        filter_chain.execute.return_value = make_supabase_response([{"id": "d1"}])

        filename_chain = MagicMock()
        filename_chain.select.return_value = filename_chain
        filename_chain.in_.return_value = filename_chain
        filename_chain.execute.return_value = make_supabase_response([
            {"id": "d1", "filename": "report.txt"},
        ])

        mock_sb.table.side_effect = [filter_chain, filename_chain]

        # RPC returns matching chunks
        rpc_chain = MagicMock()
        rpc_chain.execute.return_value = make_supabase_response([
            {"id": "c1", "document_id": "d1", "content": "hello", "chunk_index": 0, "similarity": 0.9},
        ])
        mock_sb.rpc.return_value = rpc_chain

        from app.retrieval import retrieve_documents
        results = retrieve_documents(
            "hello", "user-1",
            metadata_filters={"document_type": "report"},
        )
        assert len(results) == 1
        assert results[0].filename == "report.txt"

        # Verify metadata filter was applied via .contains()
        filter_chain.contains.assert_called_once_with("metadata", {"document_type": "report"})

        # Verify filter_document_ids was passed to RPC
        rpc_args = mock_sb.rpc.call_args[0][1]
        assert rpc_args["filter_document_ids"] == ["d1"]

    @patch("app.retrieval.generate_embeddings")
    @patch("app.retrieval._supabase")
    def test_retrieve_with_metadata_filters_no_matches(self, mock_sb, mock_embed):
        """Should return empty list when no documents match metadata filters."""
        mock_embed.return_value = [[0.1] * 1536]

        # Metadata filter returns no documents
        table_chain = MagicMock()
        table_chain.select.return_value = table_chain
        table_chain.eq.return_value = table_chain
        table_chain.contains.return_value = table_chain
        table_chain.execute.return_value = make_supabase_response([])
        mock_sb.table.return_value = table_chain

        from app.retrieval import retrieve_documents
        results = retrieve_documents(
            "hello", "user-1",
            metadata_filters={"document_type": "nonexistent"},
        )
        assert results == []

        # Should NOT have called embeddings or RPC
        mock_embed.assert_not_called()
        mock_sb.rpc.assert_not_called()


class TestRRFFuse:
    def test_rrf_fuse_basic(self):
        """Chunk appearing in both lists should score highest."""
        vector = [
            {"id": "c1", "document_id": "d1", "content": "a", "chunk_index": 0, "similarity": 0.9},
            {"id": "c2", "document_id": "d1", "content": "b", "chunk_index": 1, "similarity": 0.8},
        ]
        keyword = [
            {"id": "c2", "document_id": "d1", "content": "b", "chunk_index": 1, "rank": 5.0},
            {"id": "c3", "document_id": "d1", "content": "c", "chunk_index": 2, "rank": 3.0},
        ]
        fused = rrf_fuse(vector, keyword)
        # c2 appears in both lists, should be ranked first
        assert fused[0]["id"] == "c2"
        assert len(fused) == 3

    def test_rrf_fuse_weights(self):
        """Higher weight on keyword should favor keyword-only results over vector-only."""
        vector = [
            {"id": "c1", "document_id": "d1", "content": "a", "chunk_index": 0, "similarity": 0.9},
        ]
        keyword = [
            {"id": "c2", "document_id": "d1", "content": "b", "chunk_index": 1, "rank": 5.0},
        ]
        # With high keyword weight, c2 should score higher than c1
        fused = rrf_fuse(vector, keyword, vector_weight=0.1, keyword_weight=10.0)
        assert fused[0]["id"] == "c2"

    def test_rrf_fuse_empty_lists(self):
        """Edge case: empty inputs should return empty list."""
        assert rrf_fuse([], []) == []
        # One empty, one non-empty — should still return results
        result = rrf_fuse([], [{"id": "c1", "document_id": "d1", "content": "a", "chunk_index": 0, "rank": 1.0}])
        assert len(result) == 1
        assert result[0]["id"] == "c1"
        assert result[0]["rrf_score"] > 0


class TestKeywordSearch:
    @patch("app.retrieval._supabase")
    def test_keyword_search(self, mock_sb):
        """Should call match_chunks_fts RPC and return results."""
        rpc_chain = MagicMock()
        rpc_chain.execute.return_value = make_supabase_response([
            {"id": "c1", "document_id": "d1", "content": "hello", "chunk_index": 0, "rank": 5.0},
        ])
        mock_sb.rpc.return_value = rpc_chain

        from app.retrieval import keyword_search
        results = keyword_search("hello", "user-1")
        assert len(results) == 1
        assert results[0]["id"] == "c1"
        mock_sb.rpc.assert_called_once()
        assert mock_sb.rpc.call_args[0][0] == "match_chunks_fts"


class TestHybridSearch:
    @patch("app.retrieval.keyword_search")
    @patch("app.retrieval.generate_embeddings")
    @patch("app.retrieval._supabase")
    def test_hybrid_search_calls_both(self, mock_sb, mock_embed, mock_kw):
        """When hybrid_search_enabled=True, both vector and keyword search should be called."""
        mock_embed.return_value = [[0.1] * 1536]

        # Vector RPC
        rpc_chain = MagicMock()
        rpc_chain.execute.return_value = make_supabase_response([
            {"id": "c1", "document_id": "d1", "content": "hello", "chunk_index": 0, "similarity": 0.9},
        ])
        mock_sb.rpc.return_value = rpc_chain

        # Keyword search
        mock_kw.return_value = [
            {"id": "c2", "document_id": "d1", "content": "world", "chunk_index": 1, "rank": 5.0},
        ]

        # Filename lookup
        table_chain = MagicMock()
        table_chain.select.return_value = table_chain
        table_chain.in_.return_value = table_chain
        table_chain.execute.return_value = make_supabase_response([
            {"id": "d1", "filename": "test.txt"},
        ])
        mock_sb.table.return_value = table_chain

        from app.retrieval import retrieve_documents
        with patch("app.config.settings.hybrid_search_enabled", True), \
             patch("app.config.settings.rerank_enabled", False):
            results = retrieve_documents("hello", "user-1")

        assert len(results) == 2
        mock_kw.assert_called_once()

    @patch("app.retrieval.keyword_search")
    @patch("app.retrieval.generate_embeddings")
    @patch("app.retrieval._supabase")
    def test_hybrid_disabled_skips_keyword(self, mock_sb, mock_embed, mock_kw):
        """When hybrid_search_enabled=False, keyword_search should not be called."""
        mock_embed.return_value = [[0.1] * 1536]

        rpc_chain = MagicMock()
        rpc_chain.execute.return_value = make_supabase_response([
            {"id": "c1", "document_id": "d1", "content": "hello", "chunk_index": 0, "similarity": 0.9},
        ])
        mock_sb.rpc.return_value = rpc_chain

        table_chain = MagicMock()
        table_chain.select.return_value = table_chain
        table_chain.in_.return_value = table_chain
        table_chain.execute.return_value = make_supabase_response([
            {"id": "d1", "filename": "test.txt"},
        ])
        mock_sb.table.return_value = table_chain

        from app.retrieval import retrieve_documents
        with patch("app.config.settings.hybrid_search_enabled", False), \
             patch("app.config.settings.rerank_enabled", False):
            results = retrieve_documents("hello", "user-1")

        assert len(results) == 1
        mock_kw.assert_not_called()
