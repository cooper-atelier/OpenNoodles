from __future__ import annotations

import json

from app.config import settings
from app.retrieval import retrieve_documents, RetrievalResult

RETRIEVE_TOOL = {
    "type": "function",
    "function": {
        "name": "retrieve_documents",
        "description": (
            "Search the user's uploaded documents for relevant information. "
            "Use this for any question that might be answered by the user's documents. "
            "You can optionally filter by metadata fields: document_type, language, topics."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "The search query to find relevant document chunks",
                },
                "metadata_filters": {
                    "type": "object",
                    "description": (
                        "Optional metadata filters to narrow search. "
                        "Supported fields: document_type (string), language (string), "
                        "topics (list of strings). Example: {\"document_type\": \"report\"}"
                    ),
                },
            },
            "required": ["query"],
        },
    },
}

QUERY_STRUCTURED_DATA_TOOL = {
    "type": "function",
    "function": {
        "name": "query_structured_data",
        "description": (
            "Query the user's structured data using SQL. Use this when the user asks about "
            "counts, statistics, or tabular information about their documents, chunks, threads, "
            "or messages. Examples: 'How many documents have I uploaded?', "
            "'What are my largest documents?', 'Show my recent threads.'"
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "The natural language query about structured data",
                },
            },
            "required": ["query"],
        },
    },
}

WEB_SEARCH_TOOL = {
    "type": "function",
    "function": {
        "name": "web_search",
        "description": (
            "Search the web for information not found in the user's documents. "
            "Use this as a fallback when retrieve_documents returns no relevant results, "
            "or when the user explicitly asks about current events, external topics, "
            "or information unlikely to be in their uploaded documents."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "The web search query",
                },
            },
            "required": ["query"],
        },
    },
}


def get_tools() -> list[dict]:
    """Build tool list based on enabled features."""
    tools = [RETRIEVE_TOOL]
    if settings.text_to_sql_enabled:
        tools.append(QUERY_STRUCTURED_DATA_TOOL)
    if settings.web_search_enabled:
        tools.append(WEB_SEARCH_TOOL)
    return tools


# Keep TOOLS as a module-level alias for backwards compatibility in tests
TOOLS = get_tools()

SYSTEM_PROMPT = (
    "You are OpenNoodles, a helpful assistant with access to the user's uploaded documents.\n\n"
    "You have the following tools:\n"
    "1. **retrieve_documents** — Search the user's uploaded documents for relevant information. "
    "Use this by default for any question that might be answered by their documents. "
    "You can filter by metadata (document_type, language, topics).\n"
    "2. **query_structured_data** — Query structured/tabular data about the user's documents, "
    "chunks, threads, and messages. Use this for counts, statistics, or listing metadata.\n"
    "3. **web_search** — Search the web for external information. Use this as a fallback when "
    "document retrieval returns no relevant results, or for current events and external topics.\n\n"
    "Always cite your sources when using retrieved content. "
    "For web search results, include the source URLs."
)


def execute_tool(name: str, arguments: str, user_id: str) -> tuple[str, list[dict]]:
    """Execute a tool call. Returns (result_string, sources_for_frontend)."""
    args = json.loads(arguments)

    if name == "retrieve_documents":
        results = retrieve_documents(
            query=args["query"],
            user_id=user_id,
            metadata_filters=args.get("metadata_filters"),
        )
        if not results:
            return "No relevant documents found.", []

        # Format results for the LLM
        parts = []
        for r in results:
            parts.append(
                f"[Source: {r.filename}, chunk {r.chunk_index}, relevance: {r.score:.2f}]\n{r.content}"
            )
        result_str = "\n\n---\n\n".join(parts)

        # Sources for the frontend
        sources = [
            {"filename": r.filename, "content": r.content[:200], "similarity": r.similarity, "score": r.score}
            for r in results
        ]
        return result_str, sources

    elif name == "query_structured_data":
        from app.text_to_sql import execute_structured_query
        return execute_structured_query(
            query=args["query"],
            user_id=user_id,
        )

    elif name == "web_search":
        from app.web_search import search_web
        return search_web(query=args["query"])

    return f"Unknown tool: {name}", []
