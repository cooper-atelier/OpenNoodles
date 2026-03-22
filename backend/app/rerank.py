from __future__ import annotations

import json
import logging

from openai import OpenAI
from pydantic import BaseModel, Field
from langsmith import traceable

from app.config import settings

logger = logging.getLogger(__name__)

_client = OpenAI(
    base_url=settings.llm_base_url,
    api_key=settings.llm_api_key,
)


class ChunkRelevance(BaseModel):
    chunk_id: str
    relevance_score: float = Field(ge=0.0, le=1.0)


class RerankResponse(BaseModel):
    scores: list[ChunkRelevance]


RERANK_PROMPT = (
    "You are a relevance scoring assistant. Given a query and a list of text chunks, "
    "score each chunk's relevance to the query on a scale of 0.0 to 1.0.\n"
    "Respond with ONLY a raw JSON object (no markdown, no code fences) with this structure:\n"
    '{"scores": [{"chunk_id": "<id>", "relevance_score": <float>}, ...]}\n'
    "Score 1.0 = highly relevant, 0.0 = not relevant at all.\n\n"
)


@traceable(name="rerank_chunks", run_type="chain")
def rerank_chunks(
    query: str,
    chunks: list[dict],
    user_settings: dict | None = None,
) -> list[ChunkRelevance]:
    """Rerank chunks by relevance to query using LLM.

    Args:
        query: The user's search query.
        chunks: List of dicts with 'chunk_id' and 'content' keys.
        user_settings: Optional user-specific LLM settings.

    Returns:
        List of ChunkRelevance sorted by relevance_score descending.
    """
    if not chunks:
        return []

    # Determine client and model
    if user_settings:
        client = OpenAI(
            base_url=user_settings["llm_base_url"],
            api_key=user_settings["llm_api_key"],
        )
        model = settings.rerank_model or user_settings.get("llm_model", settings.llm_model)
    else:
        client = _client
        model = settings.rerank_model or settings.llm_model

    # Build chunk list for the prompt
    chunk_text = "\n\n".join(
        f"[Chunk {c['chunk_id']}]\n{c['content']}" for c in chunks
    )

    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": RERANK_PROMPT},
            {"role": "user", "content": f"Query: {query}\n\nChunks:\n{chunk_text}"},
        ],
        temperature=0,
    )

    raw = response.choices[0].message.content
    if not raw:
        logger.warning("LLM returned empty content for reranking")
        return []

    try:
        parsed = json.loads(raw.strip())
    except json.JSONDecodeError as e:
        logger.warning(f"Failed to parse rerank JSON: {e}\nRaw: {raw[:500]}")
        return []

    result = RerankResponse.model_validate(parsed)
    return sorted(result.scores, key=lambda s: s.relevance_score, reverse=True)
