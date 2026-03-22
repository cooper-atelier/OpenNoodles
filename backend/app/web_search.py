from __future__ import annotations

import logging

import httpx
from langsmith import traceable

from app.config import settings

logger = logging.getLogger(__name__)


@traceable(name="web_search", run_type="tool")
def search_web(
    query: str,
    max_results: int | None = None,
) -> tuple[str, list[dict]]:
    """Search the web using Tavily API. Returns (result_string, sources)."""
    api_key = settings.web_search_api_key
    if not api_key:
        return (
            "Web search is not configured. Please set the WEB_SEARCH_API_KEY environment variable.",
            [],
        )

    max_results = max_results or settings.web_search_max_results

    try:
        response = httpx.post(
            "https://api.tavily.com/search",
            json={
                "api_key": api_key,
                "query": query,
                "max_results": max_results,
                "include_answer": True,
            },
            timeout=10.0,
        )
        response.raise_for_status()
        data = response.json()
    except httpx.HTTPStatusError as e:
        logger.exception("Tavily API HTTP error")
        return f"Web search failed: HTTP {e.response.status_code}", []
    except httpx.RequestError as e:
        logger.exception("Tavily API request error")
        return f"Web search failed: {e}", []

    # Format results
    results = data.get("results", [])
    answer = data.get("answer", "")

    if not results:
        return "Web search returned no results.", []

    parts = []
    if answer:
        parts.append(f"Summary: {answer}\n")

    sources = []
    for i, r in enumerate(results, 1):
        title = r.get("title", "Untitled")
        url = r.get("url", "")
        content = r.get("content", "")
        score = r.get("score", 0.0)

        parts.append(f"[{i}] {title}\n{url}\n{content[:300]}\n")

        sources.append({
            "url": url,
            "title": title,
            "content": content[:200],
            "similarity": score,
        })

    result_str = "\n".join(parts)
    return result_str, sources
