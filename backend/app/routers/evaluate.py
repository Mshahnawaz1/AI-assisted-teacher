from __future__ import annotations

from fastapi import APIRouter, HTTPException, status

from app.schemas.evaluate import EvaluateRequest, EvaluateResponse
from app.services.evaluator import evaluate_answer

router = APIRouter(prefix="/evaluate", tags=["evaluate"])


@router.post(
    "",
    response_model=EvaluateResponse,
    summary="Evaluate a student's answer against a reference answer",
    status_code=status.HTTP_200_OK,
)
async def evaluate(payload: EvaluateRequest) -> EvaluateResponse:
    """Score a student answer on a 0–10 scale using an LLM.

    Returns a structured evaluation including score, explanation,
    and lists of correct / missing / incorrect concepts.
    """
    try:
        return await evaluate_answer(
            question=payload.question,
            reference_answer=payload.reference_answer,
            student_answer=payload.student_answer,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"LLM evaluation failed: {exc}",
        ) from exc
