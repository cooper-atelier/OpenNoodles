"""Format-agnostic document parsing using docling for rich formats."""

from __future__ import annotations

import logging
import tempfile
from pathlib import Path

from langsmith import traceable

logger = logging.getLogger(__name__)

SUPPORTED_EXTENSIONS = {".txt", ".md", ".pdf", ".docx", ".html", ".htm"}

_converter = None


def _get_converter():
    """Lazy-init DocumentConverter singleton (loads ML models on first use)."""
    global _converter
    if _converter is None:
        from docling.document_converter import DocumentConverter
        _converter = DocumentConverter()
    return _converter


@traceable(name="parse_document", run_type="tool")
def parse_document(file_bytes: bytes, filename: str) -> str:
    """Parse document bytes into plain text / markdown.

    - .txt → UTF-8 decode
    - .md  → UTF-8 decode
    - .pdf, .docx, .html, .htm → docling → markdown
    """
    ext = Path(filename).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise ValueError(f"Unsupported file extension: {ext}. Supported: {', '.join(sorted(SUPPORTED_EXTENSIONS))}")

    if ext in {".txt", ".md"}:
        return file_bytes.decode("utf-8")

    # Rich formats: write to temp file, convert via docling
    converter = _get_converter()
    with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp:
        tmp.write(file_bytes)
        tmp.flush()
        tmp_path = tmp.name

    try:
        result = converter.convert(tmp_path)
        markdown = result.document.export_to_markdown()
    except Exception as e:
        logger.warning(f"Docling conversion failed for {filename}: {e}")
        markdown = ""

    Path(tmp_path).unlink(missing_ok=True)

    if not markdown or not markdown.strip():
        raise ValueError(f"Conversion failed for {filename}: docling could not extract text from this file")

    return markdown
