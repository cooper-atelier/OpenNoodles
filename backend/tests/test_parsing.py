"""Tests for app.parsing — format-agnostic document parsing."""

import pytest
from unittest.mock import patch, MagicMock


class TestParseDocument:
    def test_parse_txt(self):
        """Plain text files should be decoded as UTF-8."""
        from app.parsing import parse_document
        result = parse_document(b"Hello world", "test.txt")
        assert result == "Hello world"

    def test_parse_md(self):
        """Markdown files should be decoded as UTF-8."""
        from app.parsing import parse_document
        result = parse_document("# Heading\nContent".encode(), "README.md")
        assert result == "# Heading\nContent"

    def test_unsupported_extension(self):
        """Unsupported extensions should raise ValueError."""
        from app.parsing import parse_document
        with pytest.raises(ValueError, match="Unsupported file extension"):
            parse_document(b"data", "script.py")

    @patch("app.parsing._get_converter")
    def test_parse_pdf_uses_docling(self, mock_get_conv):
        """PDF files should be processed through docling."""
        mock_conv = MagicMock()
        mock_result = MagicMock()
        mock_result.document.export_to_markdown.return_value = "# PDF Content"
        mock_conv.convert.return_value = mock_result
        mock_get_conv.return_value = mock_conv

        from app.parsing import parse_document
        result = parse_document(b"%PDF-fake", "report.pdf")

        assert result == "# PDF Content"
        mock_conv.convert.assert_called_once()

    @patch("app.parsing._get_converter")
    def test_parse_docx_uses_docling(self, mock_get_conv):
        """DOCX files should be processed through docling."""
        mock_conv = MagicMock()
        mock_result = MagicMock()
        mock_result.document.export_to_markdown.return_value = "# DOCX Content"
        mock_conv.convert.return_value = mock_result
        mock_get_conv.return_value = mock_conv

        from app.parsing import parse_document
        result = parse_document(b"PK\x03\x04fake", "doc.docx")

        assert result == "# DOCX Content"
        mock_conv.convert.assert_called_once()

    @patch("app.parsing._get_converter")
    def test_parse_html_uses_docling(self, mock_get_conv):
        """HTML files should be processed through docling."""
        mock_conv = MagicMock()
        mock_result = MagicMock()
        mock_result.document.export_to_markdown.return_value = "# HTML Content"
        mock_conv.convert.return_value = mock_result
        mock_get_conv.return_value = mock_conv

        from app.parsing import parse_document
        result = parse_document(b"<html><body>Hi</body></html>", "page.html")

        assert result == "# HTML Content"
        mock_conv.convert.assert_called_once()

    @patch("app.parsing._get_converter")
    def test_parse_htm_uses_docling(self, mock_get_conv):
        """HTM files should be processed through docling."""
        mock_conv = MagicMock()
        mock_result = MagicMock()
        mock_result.document.export_to_markdown.return_value = "# HTM Content"
        mock_conv.convert.return_value = mock_result
        mock_get_conv.return_value = mock_conv

        from app.parsing import parse_document
        result = parse_document(b"<html><body>Hi</body></html>", "page.htm")

        assert result == "# HTM Content"
        mock_conv.convert.assert_called_once()
