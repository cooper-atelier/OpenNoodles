from __future__ import annotations

from pydantic import BaseModel

from app.config import settings


class ChunkResult(BaseModel):
    content: str
    chunk_index: int
    token_count: int


def _estimate_tokens(text: str) -> int:
    """Approximate token count (~4 chars per token)."""
    return len(text) // 4


# Separators ordered by priority: markdown headings, paragraphs, lines, sentences, spaces
_MD_SEPARATORS = ["\n# ", "\n## ", "\n### ", "\n\n", "\n", ". ", " "]
_TXT_SEPARATORS = ["\n\n", "\n", ". ", " "]


def _split_text(text: str, separators: list[str], max_chars: int) -> list[str]:
    """Recursively split text using the separator hierarchy."""
    if _estimate_tokens(text) <= settings.chunk_size:
        return [text]

    # Try each separator in order
    for i, sep in enumerate(separators):
        if sep in text:
            parts = text.split(sep)
            chunks: list[str] = []
            current = ""
            for part in parts:
                candidate = current + sep + part if current else part
                if _estimate_tokens(candidate) > settings.chunk_size and current:
                    chunks.append(current)
                    current = part
                else:
                    current = candidate
            if current:
                chunks.append(current)

            # If we actually split into multiple pieces, recurse on any oversized chunks
            if len(chunks) > 1:
                result = []
                remaining_seps = separators[i + 1:]
                for chunk in chunks:
                    if _estimate_tokens(chunk) > settings.chunk_size and remaining_seps:
                        result.extend(_split_text(chunk, remaining_seps, max_chars))
                    else:
                        result.append(chunk)
                return result

    # Last resort: hard split by character count
    result = []
    for i in range(0, len(text), max_chars):
        result.append(text[i:i + max_chars])
    return result


def chunk_text(text: str, is_markdown: bool = False) -> list[ChunkResult]:
    """Split text into overlapping chunks respecting content boundaries."""
    separators = _MD_SEPARATORS if is_markdown else _TXT_SEPARATORS
    max_chars = settings.chunk_size * 4  # approximate chars for token limit

    raw_chunks = _split_text(text.strip(), separators, max_chars)

    # Apply overlap: prepend tail of previous chunk
    overlap_chars = settings.chunk_overlap * 4
    results: list[ChunkResult] = []
    for idx, chunk in enumerate(raw_chunks):
        content = chunk.strip()
        if not content:
            continue
        # Add overlap from previous chunk
        if idx > 0 and overlap_chars > 0:
            prev = raw_chunks[idx - 1].strip()
            overlap_text = prev[-overlap_chars:]
            content = overlap_text + " " + content

        results.append(ChunkResult(
            content=content,
            chunk_index=len(results),
            token_count=_estimate_tokens(content),
        ))

    return results
