"""Business logic for the /evaluate endpoint.

Single structured LLM call — no LangGraph needed (per AGENTS.md spec).
The service runs the synchronous LangChain chain in a thread-pool executor
so it never blocks the FastAPI event loop.

Structured output strategy
---------------------------
We try `with_structured_output` first (tool-calling / JSON-schema mode).
If the model doesn't support JSON-schema response format we fall back to a
prompt-level JSON instruction and parse the response manually.  This lets
the service work with both powerful models (GPT-4o, Gemini) *and* smaller
open-weight models that only support plain completion.
"""

from __future__ import annotations

import asyncio
import json
import re
from functools import partial

from langchain_core.messages import BaseMessage
from langchain_core.prompts import ChatPromptTemplate

from app.core.llm import get_llm
from app.schemas.evaluate import EvaluateResponse, _LLMEvalResult

# ── Prompt ────────────────────────────────────────────────────────────────────

_SYSTEM_PROMPT = """\
You are an expert teacher and exam grader. Your task is to evaluate a student's \
answer against a reference answer for a given question.

Evaluate the student's answer on four dimensions:
1. **Correctness** — Is the content factually accurate?
2. **Relevance** — Does the answer address the actual question?
3. **Completeness** — Does it cover the key points in the reference answer?
4. **Clarity** — Is it well-expressed and unambiguous?

You MUST respond with a single valid JSON object — nothing else, no markdown, \
no explanation outside the JSON. Use this exact schema:

{{
  "score": <float 0-10>,
  "explanation": "<2-4 sentence justification>",
  "correct_concepts": ["<concept>", ...],
  "missing_concepts": ["<concept>", ...],
  "incorrect_concepts": ["<concept>", ...]
}}

Rules:
- score: float in [0, 10]. 10 = perfect, 0 = completely wrong/irrelevant.
- explanation: 2-4 sentences justifying the score.
- correct_concepts: key concepts the student answered correctly.
- missing_concepts: key concepts from the reference answer that the student omitted.
- incorrect_concepts: things the student stated that are factually wrong.
- Base your evaluation on semantic meaning, not exact wording.\
"""

_HUMAN_TEMPLATE = """\
Question:
{question}

Reference Answer:
{reference_answer}

Student Answer:
{student_answer}\
"""

_PROMPT = ChatPromptTemplate.from_messages(
    [
        ("system", _SYSTEM_PROMPT),
        ("human", _HUMAN_TEMPLATE),
    ]
)


# ── Helpers ───────────────────────────────────────────────────────────────────

def _extract_json(text: str) -> dict:
    """Pull the first JSON object out of a (possibly noisy) LLM response."""
    # Try direct parse first
    try:
        return json.loads(text.strip())
    except json.JSONDecodeError:
        pass
    # Try to find JSON inside a markdown code block
    m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if m:
        return json.loads(m.group(1))
    # Find the outermost {...} in the response
    m = re.search(r"\{.*\}", text, re.DOTALL)
    if m:
        return json.loads(m.group(0))
    raise ValueError(f"No JSON object found in LLM response: {text!r}")


def _parse_result(data: dict) -> _LLMEvalResult:
    return _LLMEvalResult(
        score=float(data["score"]),
        explanation=str(data.get("explanation", "")),
        correct_concepts=list(data.get("correct_concepts") or []),
        missing_concepts=list(data.get("missing_concepts") or []),
        incorrect_concepts=list(data.get("incorrect_concepts") or []),
    )


# ── Core sync function ─────────────────────────────────────────────────────────

def _run_evaluation(
    question: str,
    reference_answer: str,
    student_answer: str,
) -> _LLMEvalResult:
    """Synchronous core — tries structured output then falls back to JSON prompt."""
    llm = get_llm()
    invoke_kwargs = {
        "question": question,
        "reference_answer": reference_answer,
        "student_answer": student_answer,
    }

    # Strategy 1: with_structured_output (tool-calling / JSON-schema)
    try:
        structured_llm = llm.with_structured_output(_LLMEvalResult)
        chain = _PROMPT | structured_llm
        result: _LLMEvalResult = chain.invoke(invoke_kwargs)
        return result
    except Exception:
        pass  # fall through to strategy 2

    # Strategy 2: plain completion + JSON parsing
    chain = _PROMPT | llm
    message: BaseMessage = chain.invoke(invoke_kwargs)
    text = message.content if hasattr(message, "content") else str(message)
    data = _extract_json(str(text))
    return _parse_result(data)


# ── Async entry-point ─────────────────────────────────────────────────────────

async def evaluate_answer(
    question: str,
    reference_answer: str,
    student_answer: str,
) -> EvaluateResponse:
    """Async entry-point called by the router.

    Runs the synchronous LangChain call in a thread-pool executor so the
    FastAPI event loop stays unblocked.
    """
    loop = asyncio.get_event_loop()
    fn = partial(_run_evaluation, question, reference_answer, student_answer)
    result: _LLMEvalResult = await loop.run_in_executor(None, fn)
    return EvaluateResponse(
        score=result.score,
        explanation=result.explanation,
        correct_concepts=result.correct_concepts,
        missing_concepts=result.missing_concepts,
        incorrect_concepts=result.incorrect_concepts,
    )
