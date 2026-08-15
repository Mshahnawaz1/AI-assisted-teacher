"""Tests for POST /evaluate.

LLM calls are fully mocked — no real API calls are made.
The suite is deterministic and costs nothing.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.schemas.evaluate import _LLMEvalResult

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

client = TestClient(app)

_GOOD_RESULT = _LLMEvalResult(
    score=8.5,
    explanation="The student correctly identified the main concepts with minor omissions.",
    correct_concepts=["photosynthesis", "chlorophyll"],
    missing_concepts=["light-dependent reactions"],
    incorrect_concepts=[],
)

_PERFECT_RESULT = _LLMEvalResult(
    score=10.0,
    explanation="The answer is complete and accurate.",
    correct_concepts=["photosynthesis", "chlorophyll", "light-dependent reactions"],
    missing_concepts=[],
    incorrect_concepts=[],
)

_ZERO_RESULT = _LLMEvalResult(
    score=0.0,
    explanation="The answer is completely unrelated to the question.",
    correct_concepts=[],
    missing_concepts=["photosynthesis", "chlorophyll", "light-dependent reactions"],
    incorrect_concepts=["the moon causes plants to grow"],
)


def _mock_evaluate(result: _LLMEvalResult):
    """Return an async-compatible patch for evaluator.evaluate_answer."""
    async def _fake(*args, **kwargs):
        from app.schemas.evaluate import EvaluateResponse
        return EvaluateResponse(
            score=result.score,
            explanation=result.explanation,
            correct_concepts=result.correct_concepts,
            missing_concepts=result.missing_concepts,
            incorrect_concepts=result.incorrect_concepts,
        )
    return _fake


# ---------------------------------------------------------------------------
# Payload fixtures
# ---------------------------------------------------------------------------

VALID_PAYLOAD = {
    "question": "What is photosynthesis?",
    "reference_answer": (
        "Photosynthesis is the process by which plants use sunlight, water, and CO2 "
        "to produce glucose and oxygen via light-dependent and light-independent reactions, "
        "facilitated by chlorophyll in the chloroplasts."
    ),
    "student_answer": (
        "Photosynthesis is when plants use sunlight and chlorophyll to make food from "
        "water and carbon dioxide."
    ),
}


# ---------------------------------------------------------------------------
# Test cases
# ---------------------------------------------------------------------------


class TestEvaluateValidRequests:
    """Happy-path tests with mocked LLM."""

    def test_returns_200_with_score(self):
        """A valid request returns HTTP 200 and a float score in [0, 10]."""
        with patch(
            "app.routers.evaluate.evaluate_answer",
            side_effect=_mock_evaluate(_GOOD_RESULT),
        ):
            resp = client.post("/evaluate", json=VALID_PAYLOAD)

        assert resp.status_code == 200
        body = resp.json()
        assert 0 <= body["score"] <= 10
        assert isinstance(body["score"], float)

    def test_response_schema_complete(self):
        """Response contains all required fields."""
        with patch(
            "app.routers.evaluate.evaluate_answer",
            side_effect=_mock_evaluate(_GOOD_RESULT),
        ):
            body = client.post("/evaluate", json=VALID_PAYLOAD).json()

        required_keys = {
            "score",
            "explanation",
            "correct_concepts",
            "missing_concepts",
            "incorrect_concepts",
        }
        assert required_keys.issubset(body.keys())

    def test_partial_score_preserved(self):
        """Float scores like 8.5 survive the round-trip intact."""
        with patch(
            "app.routers.evaluate.evaluate_answer",
            side_effect=_mock_evaluate(_GOOD_RESULT),
        ):
            body = client.post("/evaluate", json=VALID_PAYLOAD).json()
        assert body["score"] == 8.5

    def test_perfect_score(self):
        """Score of 10.0 and empty missing/incorrect lists are returned correctly."""
        with patch(
            "app.routers.evaluate.evaluate_answer",
            side_effect=_mock_evaluate(_PERFECT_RESULT),
        ):
            body = client.post("/evaluate", json=VALID_PAYLOAD).json()
        assert body["score"] == 10.0
        assert body["missing_concepts"] == []
        assert body["incorrect_concepts"] == []

    def test_zero_score(self):
        """Score of 0.0 with populated missing/incorrect lists is returned correctly."""
        with patch(
            "app.routers.evaluate.evaluate_answer",
            side_effect=_mock_evaluate(_ZERO_RESULT),
        ):
            body = client.post("/evaluate", json=VALID_PAYLOAD).json()
        assert body["score"] == 0.0
        assert len(body["missing_concepts"]) > 0
        assert len(body["incorrect_concepts"]) > 0


class TestEvaluateInputValidation:
    """Pydantic/FastAPI input validation — no LLM calls needed."""

    def test_missing_question_returns_422(self):
        payload = {k: v for k, v in VALID_PAYLOAD.items() if k != "question"}
        resp = client.post("/evaluate", json=payload)
        assert resp.status_code == 422

    def test_missing_reference_answer_returns_422(self):
        payload = {k: v for k, v in VALID_PAYLOAD.items() if k != "reference_answer"}
        resp = client.post("/evaluate", json=payload)
        assert resp.status_code == 422

    def test_missing_student_answer_returns_422(self):
        payload = {k: v for k, v in VALID_PAYLOAD.items() if k != "student_answer"}
        resp = client.post("/evaluate", json=payload)
        assert resp.status_code == 422

    def test_empty_string_question_returns_422(self):
        payload = {**VALID_PAYLOAD, "question": ""}
        resp = client.post("/evaluate", json=payload)
        assert resp.status_code == 422

    def test_empty_student_answer_returns_422(self):
        payload = {**VALID_PAYLOAD, "student_answer": ""}
        resp = client.post("/evaluate", json=payload)
        assert resp.status_code == 422

    def test_empty_body_returns_422(self):
        resp = client.post("/evaluate", json={})
        assert resp.status_code == 422


class TestEvaluateErrorHandling:
    """Graceful error handling when the LLM layer raises."""

    def test_llm_failure_returns_502(self):
        """When the service raises unexpectedly, the router returns 502."""
        async def _explode(*args, **kwargs):
            raise RuntimeError("OpenRouter timeout")

        with patch("app.routers.evaluate.evaluate_answer", side_effect=_explode):
            resp = client.post("/evaluate", json=VALID_PAYLOAD)

        assert resp.status_code == 502
        assert "LLM evaluation failed" in resp.json()["detail"]


class TestHealthEndpoint:
    def test_health_returns_ok(self):
        resp = client.get("/health")
        assert resp.status_code == 200
        assert resp.json() == {"status": "ok"}
