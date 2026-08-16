from __future__ import annotations

import io
from unittest.mock import patch
from fastapi import UploadFile
from fastapi.testclient import TestClient

from app.main import app
from app.schemas.generate import (
    _AnsweredQuestion,
    _AnsweredQuestionList,
    _ExtractedQuestion,
    _ExtractedQuestionList,
    _PatternReport,
    _RawQuestion,
    _RawQuestionList,
    _TopicPattern,
)
from app.services.generator import _run_generation
from app.services.utils import extract_text_from_pdf

client = TestClient(app)

PAPER_TEXT = """\
1. Define velocity and give its SI unit. (2 marks)
2. Calculate the acceleration of a car from rest to 20 m/s in 5 seconds. (3 marks)
"""


def _make_mock_data():
    extracted = _ExtractedQuestionList(
        questions=[
            _ExtractedQuestion(
                question="Define velocity and give its SI unit.",
                topic="Kinematics",
                marks=2,
                question_type="short-answer",
                difficulty="easy",
            )
        ]
    )
    pattern_report = _PatternReport(
        recurring_topics=[_TopicPattern(topic="Kinematics", frequency=1)],
        dominant_question_types=["short-answer"],
        difficulty_distribution={"easy": 1},
        summary="Kinematics focus.",
    )
    raw = _RawQuestionList(
        questions=[
            _RawQuestion(
                question="Explain uniform acceleration.",
                topic="Kinematics",
                question_type="short-answer",
                difficulty="medium",
            )
        ]
    )
    answered = _AnsweredQuestionList(
        questions=[
            _AnsweredQuestion(
                question="Explain uniform acceleration.",
                answer="Rate of change of velocity remains constant over time.",
                topic="Kinematics",
                question_type="short-answer",
                difficulty="medium",
                marks=2,
                marking_notes="Award 2 marks for constant rate of change.",
            )
        ]
    )
    return extracted, pattern_report, raw, answered


def _minimal_pdf_bytes() -> bytes:
    return (
        b"%PDF-1.4\n"
        b"1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n"
        b"2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n"
        b"3 0 obj<</Type/Page/MediaBox[0 0 612 792]/Parent 2 0 R"
        b"/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>endobj\n"
        b"4 0 obj<</Length 44>>stream\n"
        b"BT /F1 12 Tf 100 700 Td (Test question 1.) Tj ET\n"
        b"endstream endobj\n"
        b"5 0 obj<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>endobj\n"
        b"xref\n0 6\n"
        b"0000000000 65535 f \n"
        b"0000000009 00000 n \n"
        b"0000000058 00000 n \n"
        b"0000000115 00000 n \n"
        b"0000000266 00000 n \n"
        b"0000000360 00000 n \n"
        b"trailer<</Size 6/Root 1 0 R>>\nstartxref\n430\n%%EOF"
    )


@patch("app.services.generator._call_structured")
def test_run_generation_pipeline(mock_call):
    extracted, pattern, raw, answered = _make_mock_data()
    mock_call.side_effect = [extracted, pattern, raw, answered]

    questions, summary = _run_generation(
        paper_text=PAPER_TEXT,
        topic="",
        count=1,
        difficulty="medium",
    )

    assert len(questions) == 1
    assert questions[0].question == "Explain uniform acceleration."
    assert questions[0].marks == 2
    assert summary == "Kinematics focus."


@patch("app.services.generator._call_structured")
@patch("app.services.generator.extract_text_from_pdf", return_value=PAPER_TEXT)
def test_generate_endpoint_success(mock_pdf, mock_call):
    extracted, pattern, raw, answered = _make_mock_data()
    mock_call.side_effect = [extracted, pattern, raw, answered]

    pdf_bytes = _minimal_pdf_bytes()
    response = client.post(
        "/generate",
        data={"count": "1", "difficulty": "medium"},
        files={"file": ("test.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["count"] == 1
    assert len(body["questions"]) == 1
    assert body["questions"][0]["question"] == "Explain uniform acceleration."
    assert body["pattern_summary"] == "Kinematics focus."


def test_generate_endpoint_non_pdf_rejected():
    response = client.post(
        "/generate",
        data={"count": "3", "difficulty": "easy"},
        files={"file": ("notes.txt", io.BytesIO(b"not pdf"), "text/plain")},
    )
    assert response.status_code == 415


def test_generate_endpoint_empty_file_rejected():
    response = client.post(
        "/generate",
        data={"count": "2"},
        files={"file": ("empty.pdf", io.BytesIO(b""), "application/pdf")},
    )
    assert response.status_code == 422


def test_extract_text_from_upload_file():
    pdf_bytes = _minimal_pdf_bytes()
    upload = UploadFile(filename="test.pdf", file=io.BytesIO(pdf_bytes))
    text = extract_text_from_pdf(upload)
    assert "Test question 1." in text
