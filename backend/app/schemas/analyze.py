"""Pydantic schemas for Challenge 3 — /analyze endpoint."""

from __future__ import annotations

from pydantic import BaseModel, Field


class SpellingError(BaseModel):
    """A single detected spelling error with location and suggestions."""

    incorrect_word: str = Field(..., description="The raw word as it appears in the document.")
    clean_word: str = Field(..., description="Lowercase, punctuation-stripped form used for lookup.")
    suggestions: list[str] = Field(
        default_factory=list,
        description="Up to 5 candidate corrections ordered by likelihood.",
    )
    page: int = Field(..., description="1-indexed page number where the word appears.")
    location: dict[str, float] = Field(
        ...,
        description="Bounding box as {x_min, y_min, x_max, y_max} in document coordinates.",
    )


class AnalyzeResponse(BaseModel):
    """Response returned by POST /analyze."""

    format: str = Field(..., description="Detected file format: 'pdf', 'png', or 'jpg'.")
    total_words: int = Field(..., description="Total word tokens extracted from the document.")
    error_count: int = Field(..., description="Number of spelling errors detected.")
    errors: list[SpellingError] = Field(
        default_factory=list,
        description="List of detected spelling errors with location and suggestions.",
    )
    annotated_doc_b64: str | None = Field(
        None,
        description=(
            "Base64-encoded annotated document (PDF bytes or PNG bytes). "
            "Decode and save with the appropriate extension."
        ),
    )
