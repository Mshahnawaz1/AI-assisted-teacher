"""FastAPI router for Challenge 3 — POST /analyze.

Accepts a PDF, PNG, or JPG upload; runs OCR + spellcheck + annotation;
returns a structured JSON response including a base64-encoded annotated document.
"""

from __future__ import annotations

from fastapi import APIRouter, File, HTTPException, UploadFile, status
from fastapi.responses import JSONResponse

from app.schemas.analyze import AnalyzeResponse, SpellingError
from app.services.ocr_spellcheck import analyze_document, get_file_format

router = APIRouter(prefix="/analyze", tags=["analyze"])

_MAX_FILE_SIZE = 20 * 1024 * 1024  # 20 MB hard cap


@router.post(
    "",
    response_model=AnalyzeResponse,
    summary="Detect spelling errors in a PDF, PNG, or JPG document",
    responses={
        200: {"description": "Structured spelling-error report with annotated document (base64)."},
        400: {"description": "Invalid or empty file."},
        413: {"description": "File exceeds the 20 MB size limit."},
        415: {"description": "Unsupported file type (only PDF, PNG, JPG are accepted)."},
        500: {"description": "Internal processing error."},
    },
)
async def analyze(
    file: UploadFile = File(..., description="PDF, PNG, or JPG document to analyse."),
) -> AnalyzeResponse:
    """Run OCR + rule-based spellcheck on an uploaded document.

    ### Workflow
    1. Validate file format (PDF / PNG / JPG).
    2. OCR via RapidOCR → word tokens with bounding boxes.
    3. Rule-based spellcheck via pyspellchecker → error list.
    4. Annotate the document (PDF highlights / image rectangles).
    5. Return errors list + base64-encoded annotated document.

    ### Response
    - `errors`: list of `{incorrect_word, clean_word, suggestions, page, location}`.
    - `annotated_doc_b64`: base64 string — decode and save as `.pdf` or `.png`.
    """
    # ── format guard ──────────────────────────────────────────────────────────
    filename = file.filename or ""
    try:
        get_file_format(filename)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, detail=str(exc))

    # ── read file bytes ───────────────────────────────────────────────────────
    file_bytes = await file.read()
    if not file_bytes:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty.")
    if len(file_bytes) > _MAX_FILE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds the {_MAX_FILE_SIZE // (1024*1024)} MB size limit.",
        )

    # ── run pipeline ──────────────────────────────────────────────────────────
    try:
        result = await analyze_document(file_bytes, filename)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Processing error: {exc}",
        )

    # ── build response ────────────────────────────────────────────────────────
    errors = [
        SpellingError(
            incorrect_word=e["incorrect_word"],
            clean_word=e["clean_word"],
            suggestions=e["suggestions"],
            page=e["page"],
            location=e["location"],
        )
        for e in result["errors"]
    ]

    return AnalyzeResponse(
        format=result["format"],
        total_words=result["total_words"],
        error_count=result["error_count"],
        errors=errors,
        annotated_doc_b64=result["annotated_doc_b64"],
    )
