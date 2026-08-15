from __future__ import annotations

from pydantic import BaseModel, Field


class EvaluateRequest(BaseModel):
    question: str = Field(..., min_length=1, description="The exam question being answered.")
    reference_answer: str = Field(..., min_length=1, description="The model/reference answer provided by the teacher.")
    student_answer: str = Field(..., min_length=1, description="The student's submitted answer.")


class EvaluateResponse(BaseModel):
    score: float = Field(..., ge=0, le=10, description="Score on a 0–10 scale (partial values like 7.5 are valid).")
    explanation: str = Field(..., description="Short justification for the score.")
    correct_concepts: list[str] = Field(default_factory=list, description="Concepts the student answered correctly.")
    missing_concepts: list[str] = Field(default_factory=list, description="Concepts present in the reference but absent from the student's answer.")
    incorrect_concepts: list[str] = Field(default_factory=list, description="Concepts the student stated incorrectly or inaccurately.")


# ── Internal schema used by the LLM structured-output call ────────────────────

class _LLMEvalResult(BaseModel):
    """Schema the LLM must fill in — mirrors EvaluateResponse."""

    score: float = Field(..., ge=0, le=10)
    explanation: str
    correct_concepts: list[str] = Field(default_factory=list)
    missing_concepts: list[str] = Field(default_factory=list)
    incorrect_concepts: list[str] = Field(default_factory=list)
