"""Tests for Challenge 3 — /analyze endpoint and underlying service functions.

All tests are fully offline: OCR and annotation calls are mocked, so no GPU /
ONNX runtime is required during CI.

Run:
    uv run pytest tests/test_analyze.py -v
"""

from __future__ import annotations

import base64
import io
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.main import app
from app.services.ocr_spellcheck import (
    _clean_token,
    _estimate_word_boxes,
    _find_spelling_errors,
    get_file_format,
)

client = TestClient(app)


# ---------------------------------------------------------------------------
# Helper — create a minimal valid PNG as bytes
# ---------------------------------------------------------------------------

def _make_png_bytes() -> bytes:
    img = Image.new("RGB", (100, 50), color=(255, 255, 255))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _make_pdf_bytes() -> bytes:
    """Create a minimal single-page PDF using PyMuPDF."""
    import pymupdf  # available in the project venv

    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((72, 72), "Helo wrold this is a tset document.", fontsize=12)
    data = doc.tobytes()
    doc.close()
    return data


# ---------------------------------------------------------------------------
# Unit — get_file_format
# ---------------------------------------------------------------------------

class TestGetFileFormat:
    def test_pdf(self):
        assert get_file_format("document.pdf") == "pdf"

    def test_png(self):
        assert get_file_format("scan.PNG") == "png"

    def test_jpg(self):
        assert get_file_format("photo.jpg") == "jpg"

    def test_jpeg_alias(self):
        assert get_file_format("image.JPEG") == "jpg"

    def test_unsupported_raises(self):
        with pytest.raises(ValueError, match="Unsupported format"):
            get_file_format("document.docx")


# ---------------------------------------------------------------------------
# Unit — _clean_token
# ---------------------------------------------------------------------------

class TestCleanToken:
    def test_strips_punctuation(self):
        assert _clean_token("hello,") == "hello"

    def test_returns_lowercase(self):
        assert _clean_token("World") == "world"

    def test_skips_digits(self):
        assert _clean_token("h3llo") is None

    def test_skips_single_char(self):
        assert _clean_token("a") is None

    def test_skips_all_caps(self):
        assert _clean_token("NASA") is None

    def test_allows_hyphenated(self):
        assert _clean_token("well-known") == "well-known"

    def test_skips_mixed_special(self):
        assert _clean_token("foo@bar") is None


# ---------------------------------------------------------------------------
# Unit — _estimate_word_boxes
# ---------------------------------------------------------------------------

class TestEstimateWordBoxes:
    def test_produces_one_entry_per_word(self):
        polygon = [[0, 0], [100, 0], [100, 20], [0, 20]]
        result = _estimate_word_boxes(polygon, "hello world", page=1)
        assert len(result) == 2

    def test_word_keys_present(self):
        polygon = [[0, 0], [80, 0], [80, 15], [0, 15]]
        result = _estimate_word_boxes(polygon, "test")
        entry = result[0]
        assert "word" in entry
        assert "page" in entry
        assert "bbox" in entry
        assert "location" in entry

    def test_page_number_propagated(self):
        polygon = [[0, 0], [50, 0], [50, 10], [0, 10]]
        result = _estimate_word_boxes(polygon, "foo", page=3)
        assert result[0]["page"] == 3


# ---------------------------------------------------------------------------
# Unit — _find_spelling_errors (real SpellChecker, no mocks)
# ---------------------------------------------------------------------------

class TestFindSpellingErrors:
    def _make_word(self, word: str, page: int = 1) -> dict:
        return {
            "word": word,
            "page": page,
            "bbox": [0.0, 0.0, 50.0, 15.0],
            "location": {"x_min": 0.0, "y_min": 0.0, "x_max": 50.0, "y_max": 15.0},
        }

    def test_detects_known_misspelling(self):
        words = [self._make_word("wrold")]
        errors = _find_spelling_errors(words)
        assert len(errors) == 1
        assert errors[0]["incorrect_word"] == "wrold"
        assert isinstance(errors[0]["suggestions"], list)

    def test_correct_word_not_flagged(self):
        words = [self._make_word("hello")]
        errors = _find_spelling_errors(words)
        assert errors == []

    def test_all_caps_ignored(self):
        words = [self._make_word("NASA")]
        errors = _find_spelling_errors(words)
        assert errors == []

    def test_digits_ignored(self):
        words = [self._make_word("h3llo")]
        errors = _find_spelling_errors(words)
        assert errors == []

    def test_max_suggestions_respected(self):
        words = [self._make_word("tset")]
        errors = _find_spelling_errors(words, max_suggestions=2)
        if errors:
            assert len(errors[0]["suggestions"]) <= 2


# ---------------------------------------------------------------------------
# Integration — POST /analyze with mocked OCR and SpellChecker
# ---------------------------------------------------------------------------

_MOCK_OCR_RESULT = (
    [
        ([[0, 0], [200, 0], [200, 20], [0, 20]], "Helo wrold correct", 0.98),
    ],
    None,
)


def _mock_ocr_call(data):
    return _MOCK_OCR_RESULT


class TestAnalyzeEndpoint:
    """HTTP-level tests; OCR is mocked to avoid ONNX dependencies in CI."""

    @patch("app.services.ocr_spellcheck._get_ocr")
    def test_png_upload_returns_200(self, mock_get_ocr):
        mock_ocr = MagicMock()
        mock_ocr.side_effect = _mock_ocr_call
        mock_get_ocr.return_value = mock_ocr

        png_bytes = _make_png_bytes()
        response = client.post(
            "/analyze",
            files={"file": ("test.png", png_bytes, "image/png")},
        )
        assert response.status_code == 200
        body = response.json()
        assert body["format"] == "png"
        assert "error_count" in body
        assert "errors" in body
        assert "annotated_doc_b64" in body

    @patch("app.services.ocr_spellcheck._get_ocr")
    def test_annotated_doc_is_valid_base64(self, mock_get_ocr):
        mock_ocr = MagicMock()
        mock_ocr.side_effect = _mock_ocr_call
        mock_get_ocr.return_value = mock_ocr

        png_bytes = _make_png_bytes()
        response = client.post(
            "/analyze",
            files={"file": ("test.png", png_bytes, "image/png")},
        )
        assert response.status_code == 200
        b64 = response.json()["annotated_doc_b64"]
        decoded = base64.b64decode(b64)
        assert len(decoded) > 0

    def test_unsupported_format_returns_415(self):
        response = client.post(
            "/analyze",
            files={"file": ("report.docx", b"fake content", "application/octet-stream")},
        )
        assert response.status_code == 415

    def test_empty_file_returns_400(self):
        response = client.post(
            "/analyze",
            files={"file": ("empty.png", b"", "image/png")},
        )
        assert response.status_code == 400

    @patch("app.services.ocr_spellcheck._get_ocr")
    def test_error_structure_matches_schema(self, mock_get_ocr):
        """Each error entry must have incorrect_word, suggestions, page, location."""
        mock_ocr = MagicMock()
        mock_ocr.side_effect = _mock_ocr_call
        mock_get_ocr.return_value = mock_ocr

        png_bytes = _make_png_bytes()
        response = client.post(
            "/analyze",
            files={"file": ("doc.png", png_bytes, "image/png")},
        )
        assert response.status_code == 200
        for err in response.json()["errors"]:
            assert "incorrect_word" in err
            assert "suggestions" in err
            assert "page" in err
            assert "location" in err

    @patch("app.services.ocr_spellcheck._get_ocr")
    def test_pdf_upload_returns_200(self, mock_get_ocr):
        mock_ocr = MagicMock()
        mock_ocr.side_effect = _mock_ocr_call
        mock_get_ocr.return_value = mock_ocr

        pdf_bytes = _make_pdf_bytes()
        response = client.post(
            "/analyze",
            files={"file": ("doc.pdf", pdf_bytes, "application/pdf")},
        )
        assert response.status_code == 200
        body = response.json()
        assert body["format"] == "pdf"
        assert isinstance(body["total_words"], int)
