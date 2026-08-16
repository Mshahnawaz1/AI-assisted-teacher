"""Challenge 3 — OCR extraction, rule-based spellcheck, and document annotation.

Pipeline:
  1. Format detection (pdf / png / jpg)
  2. OCR via RapidOCR  →  word list with bounding boxes
  3. Rule-based spellcheck via pyspellchecker  →  error list
  4. Annotation
       • PDF  → native PyMuPDF highlight annotations
       • Image → PIL red rectangle overlays
  5. Return structured result + base64-encoded annotated document

No LLM is used in Phase 3 — the spellchecker is fully rule-based.
"""

from __future__ import annotations

import asyncio
import base64
import io
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw
import pymupdf
from rapidocr_onnxruntime import RapidOCR
from spellchecker import SpellChecker

# ---------------------------------------------------------------------------
# Module-level singletons (initialised once, reused across requests)
# ---------------------------------------------------------------------------
_ocr: RapidOCR | None = None
_spell: SpellChecker | None = None
_executor = ThreadPoolExecutor(max_workers=2)


def _get_ocr() -> RapidOCR:
    global _ocr
    if _ocr is None:
        _ocr = RapidOCR()
    return _ocr


def _get_spell() -> SpellChecker:
    global _spell
    if _spell is None:
        _spell = SpellChecker()
    return _spell


# ---------------------------------------------------------------------------
# 1. Format detection
# ---------------------------------------------------------------------------

SUPPORTED_EXTENSIONS = {"pdf", "png", "jpg", "jpeg"}


def get_file_format(filename: str) -> str:
    """Return normalised format string: 'pdf', 'png', or 'jpg'.

    Raises ValueError for unsupported extensions.
    """
    ext = Path(filename).suffix.lower().lstrip(".")
    if ext in ("jpg", "jpeg"):
        return "jpg"
    if ext in ("png", "pdf"):
        return ext
    raise ValueError(
        f"Unsupported format: '{ext}'. Only PDF, PNG, and JPG/JPEG are supported."
    )


# ---------------------------------------------------------------------------
# 2. OCR extraction helpers
# ---------------------------------------------------------------------------

def _estimate_word_boxes(
    line_polygon: list[list[float]],
    line_text: str,
    page: int = 1,
    scale_x: float = 1.0,
    scale_y: float = 1.0,
) -> list[dict[str, Any]]:
    """Estimate per-word bounding boxes from an OCR line polygon.

    RapidOCR returns one polygon + text per detected text-line.  We split the
    line into words and distribute the x-extent proportionally to character
    positions (a cheap but effective approximation).
    """
    x_min = min(p[0] for p in line_polygon) * scale_x
    x_max = max(p[0] for p in line_polygon) * scale_x
    y_min = min(p[1] for p in line_polygon) * scale_y
    y_max = max(p[1] for p in line_polygon) * scale_y

    line_width = x_max - x_min
    total_chars = len(line_text)
    words: list[dict[str, Any]] = []

    for match in re.finditer(r"\S+", line_text):
        raw_word = match.group(0)
        start_idx, end_idx = match.start(), match.end()
        word_x_min = x_min + (start_idx / total_chars) * line_width if total_chars else x_min
        word_x_max = x_min + (end_idx / total_chars) * line_width if total_chars else x_max
        bbox = [
            round(word_x_min, 2),
            round(y_min, 2),
            round(word_x_max, 2),
            round(y_max, 2),
        ]
        words.append(
            {
                "word": raw_word,
                "page": page,
                "bbox": bbox,
                "location": {
                    "x_min": bbox[0],
                    "y_min": bbox[1],
                    "x_max": bbox[2],
                    "y_max": bbox[3],
                },
            }
        )
    return words


def _extract_ocr_words_sync(file_bytes: bytes, filename: str) -> tuple[str, list[dict]]:
    """Synchronous OCR extraction.  Called via executor to avoid blocking the event loop."""
    ocr = _get_ocr()
    fmt = get_file_format(filename)

    if fmt == "pdf":
        doc = pymupdf.open(stream=file_bytes, filetype="pdf")
        words: list[dict] = []
        for page_idx, page in enumerate(doc, start=1):
            pix = page.get_pixmap(dpi=150)
            results, _ = ocr(pix.tobytes("png"))
            if not results:
                continue
            scale_x = page.rect.width / pix.width
            scale_y = page.rect.height / pix.height
            for poly, text, _conf in results:
                words.extend(
                    _estimate_word_boxes(poly, text, page=page_idx, scale_x=scale_x, scale_y=scale_y)
                )
        doc.close()
        return fmt, words

    # PNG / JPG — pass raw bytes directly
    results, _ = ocr(file_bytes)
    words = []
    if results:
        for poly, text, _conf in results:
            words.extend(_estimate_word_boxes(poly, text, page=1))
    return fmt, words


# ---------------------------------------------------------------------------
# 3. Spellcheck
# ---------------------------------------------------------------------------

def _clean_token(word: str) -> str | None:
    """Strip surrounding punctuation and filter tokens we should not check.

    Skips:
    - single characters
    - tokens containing digits
    - ALL-CAPS tokens (abbreviations / acronyms)
    - tokens that are not pure alphabetic (allows hyphenated words)
    """
    cleaned = re.sub(r"^[^\w]+|[^\w]+$", "", word)
    if len(cleaned) <= 1:
        return None
    if any(c.isdigit() for c in cleaned):
        return None
    if cleaned.isupper():
        return None
    if not re.match(r"^[A-Za-z]+(-[A-Za-z]+)*$", cleaned):
        return None
    return cleaned.lower()


def _find_spelling_errors(words: list[dict], max_suggestions: int = 5) -> list[dict]:
    """Run pyspellchecker over the word list and return error records."""
    spell = _get_spell()
    errors: list[dict] = []
    for item in words:
        clean = _clean_token(item["word"])
        if not clean:
            continue
        if clean in spell.unknown([clean]):
            suggestions = list(spell.candidates(clean) or [])[:max_suggestions]
            errors.append(
                {
                    "incorrect_word": item["word"],
                    "clean_word": clean,
                    "suggestions": suggestions,
                    "page": item["page"],
                    "bbox": item["bbox"],
                    "location": item["location"],
                }
            )
    return errors


# ---------------------------------------------------------------------------
# 4. Annotation
# ---------------------------------------------------------------------------

def _annotate_image_sync(file_bytes: bytes, errors: list[dict]) -> bytes:
    """Draw red rectangles over spelling errors on an image.

    Returns annotated image as PNG bytes.
    """
    img = Image.open(io.BytesIO(file_bytes)).convert("RGB")
    draw = ImageDraw.Draw(img)
    for err in errors:
        bbox = err["bbox"]  # [x_min, y_min, x_max, y_max]
        draw.rectangle(bbox, outline="red", width=2)
        if err.get("suggestions"):
            draw.text(
                (bbox[0], max(0, bbox[1] - 12)),
                f"-> {err['suggestions'][0]}",
                fill="red",
            )
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _annotate_pdf_sync(file_bytes: bytes, errors: list[dict]) -> bytes:
    """Add native PyMuPDF highlight annotations to a PDF.

    Returns annotated PDF as bytes.
    """
    doc = pymupdf.open(stream=file_bytes, filetype="pdf")
    errors_by_page: dict[int, list[dict]] = {}
    for err in errors:
        errors_by_page.setdefault(err["page"], []).append(err)

    for page_idx, page in enumerate(doc, start=1):
        for err in errors_by_page.get(page_idx, []):
            bbox = err["bbox"]
            rect = pymupdf.Rect(bbox[0], bbox[1], bbox[2], bbox[3])
            annot = page.add_highlight_annot(rect)
            annot.set_colors(stroke=(1.0, 0.2, 0.2))
            suggs = ", ".join(err.get("suggestions", []))
            annot.set_info(
                content=f"Typo: '{err['incorrect_word']}' | Suggestions: {suggs}"
            )
            annot.update()

    out_bytes = doc.tobytes()
    doc.close()
    return out_bytes


# ---------------------------------------------------------------------------
# 5. Public async entry point
# ---------------------------------------------------------------------------

async def analyze_document(file_bytes: bytes, filename: str) -> dict[str, Any]:
    """Analyse an uploaded document for spelling errors (async, non-blocking).

    Args:
        file_bytes: Raw bytes of the uploaded file.
        filename:   Original filename (used for extension/format detection).

    Returns a dict with keys:
        format, total_words, error_count, errors, annotated_doc_bytes
    """
    loop = asyncio.get_event_loop()

    # OCR extraction runs in a thread pool to avoid blocking the event loop
    fmt, words = await loop.run_in_executor(
        _executor, _extract_ocr_words_sync, file_bytes, filename
    )

    # Spellcheck is CPU-only / fast — keep on the executor to be safe
    errors = await loop.run_in_executor(_executor, _find_spelling_errors, words)

    # Annotation
    if fmt == "pdf":
        annotated_bytes: bytes = await loop.run_in_executor(
            _executor, _annotate_pdf_sync, file_bytes, errors
        )
    else:
        annotated_bytes = await loop.run_in_executor(
            _executor, _annotate_image_sync, file_bytes, errors
        )

    annotated_b64 = base64.b64encode(annotated_bytes).decode("utf-8")

    return {
        "format": fmt,
        "total_words": len(words),
        "error_count": len(errors),
        "errors": errors,
        "annotated_doc_bytes": annotated_bytes,
        "annotated_doc_b64": annotated_b64,
    }
