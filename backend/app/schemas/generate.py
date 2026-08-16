from __future__ import annotations

from enum import Enum
from pydantic import BaseModel, Field


class Difficulty(str, Enum):
    easy = "easy"
    medium = "medium"
    hard = "hard"


class _ExtractedQuestion(BaseModel):
    question: str = Field(..., description="The exam question as it appears in the paper.")
    topic: str = Field(default="", description="Topic/subject area covered.")
    marks: int = Field(default=1, ge=1, description="Mark allocation.")
    question_type: str = Field(default="", description="Question type.")
    difficulty: str = Field(default="", description="Estimated difficulty.")


class _ExtractedQuestionList(BaseModel):
    questions: list[_ExtractedQuestion] = Field(default_factory=list)


class _TopicPattern(BaseModel):
    topic: str = Field(..., description="Name of the recurring topic.")
    frequency: int = Field(default=1, ge=1, description="Frequency of appearance.")
    common_question_types: list[str] = Field(default_factory=list)
    typical_marks: list[int] = Field(default_factory=list)
    typical_difficulty: str = Field(default="")


class _PatternReport(BaseModel):
    recurring_topics: list[_TopicPattern] = Field(default_factory=list)
    dominant_question_types: list[str] = Field(default_factory=list)
    difficulty_distribution: dict[str, int] = Field(default_factory=dict)
    summary: str = Field(default="", description="Summary of recurring topics and patterns.")


class _RawQuestion(BaseModel):
    question: str = Field(..., description="The generated question text.")
    topic: str = Field(..., description="Target topic.")
    question_type: str = Field(..., description="Question type.")
    difficulty: str = Field(..., description="Difficulty level.")


class _RawQuestionList(BaseModel):
    questions: list[_RawQuestion] = Field(default_factory=list)


class _AnsweredQuestion(BaseModel):
    question: str = Field(..., description="The exam question text.")
    answer: str = Field(..., description="Model answer.")
    topic: str = Field(..., description="Question topic.")
    question_type: str = Field(..., description="Question type.")
    difficulty: str = Field(..., description="Difficulty level.")
    marks: int = Field(..., ge=1, description="Marks allocated.")
    marking_notes: str = Field(default="", description="Marking guidance.")


class _AnsweredQuestionList(BaseModel):
    questions: list[_AnsweredQuestion] = Field(default_factory=list)


class GeneratedQuestion(BaseModel):
    question: str
    answer: str
    topic: str
    difficulty: str
    marks: int
    question_type: str
    marking_notes: str = ""


class GenerateResponse(BaseModel):
    count: int = Field(..., description="Number of questions returned.")
    pattern_summary: str = Field(default="", description="Summary of patterns from the source paper.")
    questions: list[GeneratedQuestion]
