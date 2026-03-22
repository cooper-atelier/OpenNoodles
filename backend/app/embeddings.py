from __future__ import annotations

from typing import Optional
from openai import OpenAI
from langsmith import traceable

from app.config import settings

_embed_client = OpenAI(
    base_url=settings.embedding_base_url,
    api_key=settings.embedding_api_key,
)


@traceable(name="generate_embeddings", run_type="embedding")
def generate_embeddings(
    texts: list[str],
    user_settings: Optional[dict] = None,
) -> list[list[float]]:
    """Generate embeddings for a batch of texts."""
    if user_settings:
        client = OpenAI(
            base_url=user_settings["embedding_base_url"],
            api_key=user_settings["embedding_api_key"],
        )
        model = user_settings["embedding_model"]
    else:
        client = _embed_client
        model = settings.embedding_model

    response = client.embeddings.create(
        model=model,
        input=texts,
    )
    return [item.embedding for item in response.data]
