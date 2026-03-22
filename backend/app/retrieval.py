from __future__ import annotations

import logging

from pydantic import BaseModel
from langsmith import traceable
from supabase import create_client

from app.config import settings
from app.embeddings import generate_embeddings

logger = logging.getLogger(__name__)

_supabase = create_client(settings.supabase_url, settings.supabase_service_key)


class RetrievalResult(BaseModel):
    chunk_id: str
    document_id: str
    content: str
    chunk_index: int
    similarity: float
    filename: str
    score: float = 0.0  # Final score after RRF / reranking


def rrf_fuse(
    vector_results: list[dict],
    keyword_results: list[dict],
    vector_weight: float = 1.0,
    keyword_weight: float = 1.0,
    k: int = 60,
) -> list[dict]:
    """Reciprocal Rank Fusion of two result lists.

    Pure function — no I/O, fully unit-testable.
    Formula: score(d) = sum( weight_r / (k + rank_r(d)) ) for each list containing d.
    """
    scores: dict[str, float] = {}
    data_map: dict[str, dict] = {}

    # Process vector results (ranked by similarity)
    for rank, r in enumerate(vector_results, start=1):
        cid = r["id"]
        scores[cid] = scores.get(cid, 0.0) + vector_weight / (k + rank)
        if cid not in data_map:
            data_map[cid] = r

    # Process keyword results (ranked by ts_rank_cd)
    for rank, r in enumerate(keyword_results, start=1):
        cid = r["id"]
        scores[cid] = scores.get(cid, 0.0) + keyword_weight / (k + rank)
        if cid not in data_map:
            data_map[cid] = r

    # Sort by fused score descending
    sorted_ids = sorted(scores, key=lambda cid: scores[cid], reverse=True)

    return [
        {**data_map[cid], "rrf_score": scores[cid]}
        for cid in sorted_ids
    ]


@traceable(name="keyword_search", run_type="retriever")
def keyword_search(
    query: str,
    user_id: str,
    match_count: int | None = None,
    filter_document_ids: list[str] | None = None,
) -> list[dict]:
    """Full-text search via match_chunks_fts RPC."""
    rpc_params = {
        "query_text": query,
        "match_user_id": user_id,
        "match_count": match_count or settings.bm25_match_count,
    }
    if filter_document_ids is not None:
        rpc_params["filter_document_ids"] = filter_document_ids

    results = _supabase.rpc("match_chunks_fts", rpc_params).execute()
    return results.data or []


@traceable(name="retrieve_documents", run_type="retriever")
def retrieve_documents(
    query: str,
    user_id: str,
    top_k: int | None = None,
    metadata_filters: dict | None = None,
) -> list[RetrievalResult]:
    """Hybrid retrieval: vector + keyword search with RRF fusion and optional reranking."""
    k = top_k or settings.retrieval_top_k

    # 1. Pre-filter by metadata if provided
    filter_document_ids = None
    if metadata_filters:
        doc_filter = (
            _supabase.table("documents")
            .select("id")
            .eq("user_id", user_id)
            .contains("metadata", metadata_filters)
            .execute()
        )
        if not doc_filter.data:
            return []
        filter_document_ids = [d["id"] for d in doc_filter.data]

    # 2. Embed query → vector search
    query_embedding = generate_embeddings([query])[0]

    rpc_params = {
        "query_embedding": query_embedding,
        "match_user_id": user_id,
        "match_count": k,
        "match_threshold": settings.retrieval_threshold,
    }
    if filter_document_ids is not None:
        rpc_params["filter_document_ids"] = filter_document_ids

    vector_data = _supabase.rpc("match_chunks", rpc_params).execute()
    vector_results = vector_data.data or []

    # 3. Hybrid search: keyword + RRF fusion
    if settings.hybrid_search_enabled:
        kw_results = keyword_search(
            query, user_id,
            match_count=settings.bm25_match_count,
            filter_document_ids=filter_document_ids,
        )
        fused = rrf_fuse(
            vector_results, kw_results,
            vector_weight=settings.vector_weight,
            keyword_weight=settings.bm25_weight,
            k=settings.rrf_k,
        )
        # Take top_k from fused results
        merged = fused[:k]
    else:
        # Vector-only mode — add rrf_score = 0 for uniform handling
        merged = [{**r, "rrf_score": 0.0} for r in vector_results]

    if not merged:
        return []

    # 4. Optional reranking
    if settings.rerank_enabled and merged:
        try:
            from app.rerank import rerank_chunks
            chunks_for_rerank = [
                {"chunk_id": r["id"], "content": r["content"]}
                for r in merged
            ]
            reranked = rerank_chunks(query, chunks_for_rerank)
            # Build lookup: chunk_id -> relevance_score
            rerank_scores = {s.chunk_id: s.relevance_score for s in reranked}
            # Apply rerank scores and filter below threshold
            for r in merged:
                r["rerank_score"] = rerank_scores.get(r["id"], 0.0)
            merged = [
                r for r in merged
                if r.get("rerank_score", 0.0) >= settings.retrieval_threshold
            ]
            merged.sort(key=lambda r: r["rerank_score"], reverse=True)
            merged = merged[:settings.rerank_top_k]
        except Exception:
            logger.exception("Reranking failed, falling back to un-reranked results")

    if not merged:
        return []

    # 5. Fetch filenames
    doc_ids = list({r["document_id"] for r in merged})
    docs = (
        _supabase.table("documents")
        .select("id, filename")
        .in_("id", doc_ids)
        .execute()
    )
    doc_map = {d["id"]: d["filename"] for d in docs.data}

    # 6. Build results with best available score
    return [
        RetrievalResult(
            chunk_id=r["id"],
            document_id=r["document_id"],
            content=r["content"],
            chunk_index=r["chunk_index"],
            similarity=r.get("similarity", 0.0),
            filename=doc_map.get(r["document_id"], "unknown"),
            score=r.get("rerank_score", r.get("rrf_score", r.get("similarity", 0.0))),
        )
        for r in merged
    ]
