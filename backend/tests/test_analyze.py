"""Tests for Challenge 3 — /analyze endpoint and underlying service functions.

All tests are fully offline: OCR calls are mocked, so no ONNX runtime is
required during CI.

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
    _find_spelling_errors,
    get_file_format,
)

client = TestClient(app)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_png_bytes() -> bytes:
    img = Image.new("RGB", (100, 50), color=(255, 255, 255))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _make_pdf_bytes() -> bytes:
    import pymupdf

    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((72, 72), "Helo wrold this is a tset document.", fontsize=12)
    data = doc.tobytes()
    doc.close()
    return data


_MOCK_OCR_RESULT = (
    [([[0, 0], [200, 0], [200, 20], [0, 20]], "Helo wrold correct", 0.98)],
    None,
)


def _mock_ocr_call(data):
    return _MOCK_OCR_RESULT


# ---------------------------------------------------------------------------
# Unit — format detection
# ---------------------------------------------------------------------------

def test_format_detection_supported():
    assert get_file_format("doc.pdf") == "pdf"
    assert get_file_format("scan.PNG") == "png"
    assert get_file_format("photo.JPEG") == "jpg"


def test_format_detection_unsupported():
    with pytest.raises(ValueError, match="Unsupported format"):
        get_file_format("report.docx")


# ---------------------------------------------------------------------------
# Unit — spellcheck (real SpellChecker, no mocks)
# ---------------------------------------------------------------------------

def _word(text: str, page: int = 1) -> dict:
    return {
        "word": text,
        "page": page,
        "bbox": [0.0, 0.0, 50.0, 15.0],
        "location": {"x_min": 0.0, "y_min": 0.0, "x_max": 50.0, "y_max": 15.0},
    }


def test_spellcheck_detects_misspelling():
    errors = _find_spelling_errors([_word("wrold")])
    assert len(errors) == 1
    assert errors[0]["incorrect_word"] == "wrold"
    assert isinstance(errors[0]["suggestions"], list)


def test_spellcheck_ignores_correct_word():
    assert _find_spelling_errors([_word("hello")]) == []


def test_spellcheck_ignores_all_caps_and_digits():
    assert _find_spelling_errors([_word("NASA"), _word("h3llo")]) == []


# ---------------------------------------------------------------------------
# Integration — POST /analyze
# ---------------------------------------------------------------------------

@patch("app.services.ocr_spellcheck._get_ocr")
def test_png_upload_happy_path(mock_get_ocr):
    """200 response with correct schema fields and valid base64 annotated doc."""
    mock_ocr = MagicMock(side_effect=_mock_ocr_call)
    mock_get_ocr.return_value = mock_ocr

    response = client.post(
        "/analyze",
        files={"file": ("test.png", _make_png_bytes(), "image/png")},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["format"] == "png"
    assert isinstance(body["error_count"], int)
    # annotated document must be valid base64
    assert len(base64.b64decode(body["annotated_doc_b64"])) > 0
    # every error entry must conform to the schema
    for err in body["errors"]:
        assert {"incorrect_word", "suggestions", "page", "location"} <= err.keys()


@patch("app.services.ocr_spellcheck._get_ocr")
def test_pdf_upload_happy_path(mock_get_ocr):
    """PDF uploads are accepted and format field is 'pdf'."""
    mock_ocr = MagicMock(side_effect=_mock_ocr_call)
    mock_get_ocr.return_value = mock_ocr

    response = client.post(
        "/analyze",
        files={"file": ("doc.pdf", _make_pdf_bytes(), "application/pdf")},
    )
    assert response.status_code == 200
    assert response.json()["format"] == "pdf"


def test_unsupported_format_returns_415():
    response = client.post(
        "/analyze",
        files={"file": ("report.docx", b"fake", "application/octet-stream")},
    )
    assert response.status_code == 415


def test_empty_file_returns_400():
    response = client.post(
        "/analyze",
        files={"file": ("empty.png", b"", "image/png")},
    )
    assert response.status_code == 400
