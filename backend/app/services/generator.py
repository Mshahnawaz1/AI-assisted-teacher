from __future__ import annotations

import asyncio
import json
from functools import partial
from typing import Any

from fastapi import UploadFile
from langchain_core.prompts import ChatPromptTemplate
from langgraph.graph import END, StateGraph
from typing_extensions import TypedDict

from app.core.llm import get_llm
from app.schemas.generate import (
    GenerateResponse,
    GeneratedQuestion,
    _AnsweredQuestion,
    _AnsweredQuestionList,
    _ExtractedQuestion,
    _ExtractedQuestionList,
    _PatternReport,
    _RawQuestion,
    _RawQuestionList,
)
from app.services.pdf import extract_text_from_pdf
from app.services.utils import extract_json

_MAX_RETRIES = 1


class _GraphState(TypedDict):
    paper_text: str
    topic: str
    count: int
    difficulty: str
    extracted_questions: list[_ExtractedQuestion]
    pattern_report: _PatternReport | None
    raw_questions: list[_RawQuestion]
    answered_questions: list[_AnsweredQuestion]
    retries: int


_EXTRACTOR_SYSTEM = """\
You are an expert exam-paper analyst.

Given the raw text of an exam paper, extract EVERY question you can identify. For each question record:
  • question   — the question text
  • topic      — the subject area / chapter covered
  • marks      — mark allocation (infer from context if not stated)
  • question_type — short-answer | essay | MCQ | problem-solving | other
  • difficulty — easy | medium | hard

Respond ONLY as a JSON object matching this schema:
{{
  "questions": [
    {{
      "question": "...",
      "topic": "...",
      "marks": 2,
      "question_type": "short-answer",
      "difficulty": "medium"
    }}
  ]
}}
No prose outside the JSON.\
"""

_EXTRACTOR_HUMAN = """\
--- PAPER TEXT ---
{paper_text}
--- END ---\
"""

_ANALYST_SYSTEM = """\
You are a curriculum analyst.

Given a list of questions extracted from a past exam paper, identify:
  • recurring_topics — topics that appear with their frequency, typical question types, typical marks, and typical difficulty
  • dominant_question_types — the 1-3 most common question formats
  • difficulty_distribution — counts for easy / medium / hard across all questions
  • summary — 2-4 sentence narrative of the most prominent patterns

Respond ONLY as a JSON object matching this schema:
{{
  "recurring_topics": [
    {{
      "topic": "...",
      "frequency": 3,
      "common_question_types": ["short-answer"],
      "typical_marks": [2, 3],
      "typical_difficulty": "medium"
    }}
  ],
  "dominant_question_types": ["short-answer", "problem-solving"],
  "difficulty_distribution": {{"easy": 2, "medium": 5, "hard": 1}},
  "summary": "..."
}}
No prose outside the JSON.\
"""

_ANALYST_HUMAN = """\
Extracted questions:
{questions_json}

Produce the pattern report now.\
"""

_GENERATOR_SYSTEM = """\
You are an expert teacher creating original exam questions.

Rules:
  • Generate EXACTLY {count} questions.
  • Do NOT copy sentences from the source paper verbatim — questions must be original.
  • Use the pattern report as inspiration for topics and formats.
  • Target difficulty: {difficulty}.
  • If a topic filter is given, all questions must be on that topic.
  • Do NOT include answers.

Respond ONLY as a JSON object:
{{
  "questions": [
    {{
      "question": "...",
      "topic": "...",
      "question_type": "short-answer",
      "difficulty": "medium"
    }}
  ]
}}
No prose outside the JSON.\
"""

_GENERATOR_HUMAN = """\
Pattern report:
Recurring topics: {recurring_topics}
Dominant question types: {dominant_question_types}
Difficulty distribution: {difficulty_distribution}
Summary: {summary}

Topic filter: {topic_filter}

Generate {count} questions now.\
"""

_ANSWERER_SYSTEM = """\
You are a senior examiner writing model answers and marking schemes.

For each question provided:
  • Write a clear, complete model answer.
  • Assign a marks value (integer >= 1).
  • Add brief marking_notes with key terms/steps and partial-credit guidance.

Respond ONLY as a JSON object:
{{
  "questions": [
    {{
      "question": "...",
      "answer": "...",
      "topic": "...",
      "question_type": "...",
      "difficulty": "...",
      "marks": 3,
      "marking_notes": "..."
    }}
  ]
}}
No prose outside the JSON.\
"""

_ANSWERER_HUMAN = """\
Questions to answer:
{questions_json}

Write model answers and marks for each question now.\
"""

_EXTRACTOR_PROMPT = ChatPromptTemplate.from_messages(
    [("system", _EXTRACTOR_SYSTEM), ("human", _EXTRACTOR_HUMAN)]
)
_ANALYST_PROMPT = ChatPromptTemplate.from_messages(
    [("system", _ANALYST_SYSTEM), ("human", _ANALYST_HUMAN)]
)
_GENERATOR_PROMPT = ChatPromptTemplate.from_messages(
    [("system", _GENERATOR_SYSTEM), ("human", _GENERATOR_HUMAN)]
)
_ANSWERER_PROMPT = ChatPromptTemplate.from_messages(
    [("system", _ANSWERER_SYSTEM), ("human", _ANSWERER_HUMAN)]
)


def _call_structured(prompt, output_schema, invoke_kwargs: dict) -> Any:
    llm = get_llm()
    try:
        chain = prompt | llm.with_structured_output(output_schema)
        return chain.invoke(invoke_kwargs)
    except Exception:
        chain = prompt | llm
        msg = chain.invoke(invoke_kwargs)
        text = msg.content if hasattr(msg, "content") else str(msg)
        data = extract_json(text)
        return output_schema(**data)


def _node_extract_questions(state: _GraphState) -> dict[str, Any]:
    result: _ExtractedQuestionList = _call_structured(
        _EXTRACTOR_PROMPT,
        _ExtractedQuestionList,
        {"paper_text": state["paper_text"][:12_000]},
    )
    return {"extracted_questions": result.questions}


def _node_analyze_patterns(state: _GraphState) -> dict[str, Any]:
    questions_json = json.dumps(
        [q.model_dump() for q in state["extracted_questions"]], indent=2
    )
    result: _PatternReport = _call_structured(
        _ANALYST_PROMPT,
        _PatternReport,
        {"questions_json": questions_json[:8_000]},
    )
    return {"pattern_report": result}


def _node_generate_questions(state: _GraphState) -> dict[str, Any]:
    report: _PatternReport = state["pattern_report"] or _PatternReport()
    recurring = ", ".join(t.topic for t in report.recurring_topics) or "general"
    dom_types = ", ".join(report.dominant_question_types) or "mixed"
    diff_dist = json.dumps(report.difficulty_distribution) if report.difficulty_distribution else "{}"

    result: _RawQuestionList = _call_structured(
        _GENERATOR_PROMPT,
        _RawQuestionList,
        {
            "count": state["count"],
            "difficulty": state["difficulty"],
            "recurring_topics": recurring,
            "dominant_question_types": dom_types,
            "difficulty_distribution": diff_dist,
            "summary": report.summary or "No summary available.",
            "topic_filter": state["topic"] or "",
        },
    )
    return {"raw_questions": result.questions}


def _node_assign_answers(state: _GraphState) -> dict[str, Any]:
    raw = state["raw_questions"]
    if not raw:
        return {"answered_questions": [], "retries": state["retries"] + 1}

    questions_json = json.dumps([q.model_dump() for q in raw], indent=2)
    result: _AnsweredQuestionList = _call_structured(
        _ANSWERER_PROMPT,
        _AnsweredQuestionList,
        {"questions_json": questions_json[:10_000]},
    )
    return {"answered_questions": result.questions, "retries": state["retries"] + 1}


def _should_retry(state: _GraphState) -> str:
    if (
        len(state["answered_questions"]) < state["count"]
        and state["retries"] <= _MAX_RETRIES
    ):
        return "generate_questions"
    return END


def build_graph() -> Any:
    g: StateGraph = StateGraph(_GraphState)
    g.add_node("extract_questions", _node_extract_questions)
    g.add_node("analyze_patterns", _node_analyze_patterns)
    g.add_node("generate_questions", _node_generate_questions)
    g.add_node("assign_answers", _node_assign_answers)

    g.set_entry_point("extract_questions")
    g.add_edge("extract_questions", "analyze_patterns")
    g.add_edge("analyze_patterns", "generate_questions")
    g.add_edge("generate_questions", "assign_answers")
    g.add_conditional_edges("assign_answers", _should_retry)
    return g.compile()


_build_graph = build_graph
_GRAPH = build_graph()
graph = _GRAPH



def _run_generation(
    paper_text: str,
    topic: str,
    count: int,
    difficulty: str,
) -> tuple[list[_AnsweredQuestion], str]:
    initial_state: _GraphState = {
        "paper_text": paper_text,
        "topic": topic,
        "count": count,
        "difficulty": difficulty,
        "extracted_questions": [],
        "pattern_report": None,
        "raw_questions": [],
        "answered_questions": [],
        "retries": 0,
    }
    final: _GraphState = _GRAPH.invoke(initial_state)
    questions = final["answered_questions"][:count]
    summary = (
        final["pattern_report"].summary
        if final.get("pattern_report") and final["pattern_report"].summary
        else ""
    )
    return questions, summary


def _extract_and_generate(
    file: UploadFile,
    topic: str,
    count: int,
    difficulty: str,
) -> tuple[list[_AnsweredQuestion], str]:
    paper_text = extract_text_from_pdf(file)
    return _run_generation(paper_text, topic, count, difficulty)


async def generate_questions(
    file: UploadFile,
    topic: str,
    count: int,
    difficulty: str,
) -> GenerateResponse:
    loop = asyncio.get_event_loop()
    fn = partial(_extract_and_generate, file, topic, count, difficulty)
    answered: list[_AnsweredQuestion]
    pattern_summary: str
    answered, pattern_summary = await loop.run_in_executor(None, fn)

    return GenerateResponse(
        count=len(answered),
        pattern_summary=pattern_summary,
        questions=[
            GeneratedQuestion(
                question=q.question,
                answer=q.answer,
                topic=q.topic,
                difficulty=q.difficulty,
                marks=q.marks,
                question_type=q.question_type,
                marking_notes=q.marking_notes,
            )
            for q in answered
        ],
    )
