from __future__ import annotations

import json
import logging
import re

from openai import OpenAI
from pydantic import BaseModel, Field
from langsmith import traceable

from app.config import settings

logger = logging.getLogger(__name__)

_client = OpenAI(
    base_url=settings.llm_base_url,
    api_key=settings.llm_api_key,
)

METADATA_TRUNCATION_LIMIT = 8000


class DocumentMetadata(BaseModel):
    title: str = ""
    author: str = ""
    date: str = ""
    document_type: str = ""
    topics: list[str] = Field(default_factory=list)
    language: str = ""
    summary: str = ""


EXTRACTION_PROMPT = (
    "Extract metadata from the following document text. "
    "Respond with ONLY a raw JSON object (no markdown, no code fences, no explanation). "
    "The JSON must have these fields:\n"
    '- "title": document title (or empty string if unknown)\n'
    '- "author": author name (or empty string if unknown)\n'
    '- "date": publication/creation date (or empty string if unknown)\n'
    '- "document_type": type of document, e.g. "report", "article", "notes", "readme", "tutorial" (or empty string)\n'
    '- "topics": list of 1-5 key topics as short strings\n'
    '- "language": language the document is written in, e.g. "English", "Chinese"\n'
    '- "summary": a 1-2 sentence summary of the document\n\n'
    "Document text:\n\n"
)

# Regex to strip ```json ... ``` or ``` ... ``` wrappers
_CODE_BLOCK_RE = re.compile(r"```(?:json)?\s*\n?(.*?)```", re.DOTALL)


def _sanitize_llm_json(raw: str) -> str:
    """Strip markdown code fences and whitespace from LLM JSON output."""
    text = raw.strip()
    match = _CODE_BLOCK_RE.search(text)
    if match:
        text = match.group(1).strip()
    return text


@traceable(name="extract_metadata", run_type="chain")
def extract_metadata(text: str) -> DocumentMetadata:
    """Extract structured metadata from document text using LLM."""
    truncated = text[:METADATA_TRUNCATION_LIMIT]

    response = _client.chat.completions.create(
        model=settings.llm_model,
        messages=[
            {"role": "system", "content": "You are a metadata extraction assistant. Always respond with ONLY raw JSON, no markdown formatting."},
            {"role": "user", "content": EXTRACTION_PROMPT + truncated},
        ],
        temperature=0,
    )

    raw = response.choices[0].message.content
    if not raw:
        logger.warning("LLM returned empty content for metadata extraction")
        return DocumentMetadata()

    sanitized = _sanitize_llm_json(raw)
    if not sanitized:
        logger.warning("LLM returned no parseable JSON for metadata extraction")
        return DocumentMetadata()

    try:
        parsed = json.loads(sanitized)
    except json.JSONDecodeError as e:
        logger.warning(f"Failed to parse metadata JSON: {e}\nRaw response: {raw[:500]}")
        return DocumentMetadata()

    return DocumentMetadata.model_validate(parsed)
