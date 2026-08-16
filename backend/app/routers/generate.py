from __future__ import annotations

from fastapi import APIRouter, File, Form, HTTPException, UploadFile, status

from app.schemas.generate import Difficulty, GenerateResponse
from app.services.generator import generate_questions

router = APIRouter(prefix="/generate", tags=["generate"])

_ALLOWED_CONTENT_TYPES = {"application/pdf"}
_MAX_FILE_SIZE = 10 * 1024 * 1024


@router.post(
    "",
    response_model=GenerateResponse,
    summary="Generate exam questions from previous-year PDF paper",
    status_code=status.HTTP_200_OK,
)
async def generate(
    file: UploadFile = File(..., description="Past-paper PDF file."),
    topic: str = Form("", max_length=200, description="Optional topic filter."),
    count: int = Form(5, ge=1, le=20, description="Number of questions to generate (1–20)."),
    difficulty: Difficulty = Form(Difficulty.medium, description="Target difficulty."),
) -> GenerateResponse:
    topic = topic.strip()

    if file.content_type not in _ALLOWED_CONTENT_TYPES:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"'{file.filename}' is not a PDF. Only PDF files are accepted.",
        )

    file.file.seek(0, 2)
    file_size = file.file.tell()
    file.file.seek(0)

    if file_size == 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"'{file.filename}' is empty.",
        )

    if file_size > _MAX_FILE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"'{file.filename}' exceeds the 10 MB size limit.",
        )

    header = await file.read(5)
    await file.seek(0)
    if not header.startswith(b"%PDF-"):
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"'{file.filename}' does not appear to be a valid PDF file.",
        )

    try:
        return await generate_questions(
            file=file,
            topic=topic,
            count=count,
            difficulty=difficulty.value,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Question generation failed: {exc}",
        ) from exc
