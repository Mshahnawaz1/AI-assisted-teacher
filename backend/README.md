# AI Coding Challenge — Backend

Integrated FastAPI backend for the AI & Software Engineering Coding Challenge.
Implements three endpoints across Phases 1–3 (see [PROGRESS.md](PROGRESS.md) for current status).

---

## Phase 1 — `/evaluate` (AI Question Evaluator) ✅

Scores a student's answer against a reference answer on a 0–10 scale using
semantic LLM reasoning (not keyword matching).

## Phase 2 — `/generate` (AI Question Generator) ✅

Accepts one or more previous-year exam PDF files and generates new, original
questions using a bounded LangGraph flow: extract patterns → generate candidates
→ retry once if short.

---

## Setup

### Prerequisites

| Tool | Version |
|---|---|
| Python | 3.13+ |
| [`uv`](https://docs.astral.sh/uv/) | latest |

### Install dependencies

```bash
# from the backend/ directory
uv sync
```

### Environment variables

Create a `.env` file in `backend/` (next to `pyproject.toml`):

```env
OPENROUTER_API_KEY=sk-or-v1-...
OPENROUTER_BASE_URL=https://openrouter.ai/api/v1
OPENROUTER_MODEL=google/gemini-2.5-pro   # or any model available on OpenRouter
```

> **Model note** — the evaluator uses `with_structured_output` (JSON-schema /
> tool-calling) when the model supports it, and automatically falls back to a
> prompt-level JSON instruction + parser for models that don't (e.g. smaller
> open-weight models). Both paths produce identical responses.

---

## Running the API

```bash
uv run uvicorn app.main:app --reload
```

- API root: `http://127.0.0.1:8000`
- Interactive docs (Swagger UI): `http://127.0.0.1:8000/docs`
- Alternative docs (ReDoc): `http://127.0.0.1:8000/redoc`

---

## API Reference — Phase 1

### `GET /health`

Simple liveness check.

**Response `200`**
```json
{"status": "ok"}
```

---

### `POST /evaluate`

Evaluate a student's answer against a reference answer.

**Request body**

| Field | Type | Required | Description |
|---|---|---|---|
| `question` | `string` | ✅ | The exam question |
| `reference_answer` | `string` | ✅ | Teacher's model answer |
| `student_answer` | `string` | ✅ | Student's submitted answer |

**Sample request**

```bash
curl -X POST http://127.0.0.1:8000/evaluate \
  -H "Content-Type: application/json" \
  -d '{
    "question": "What is the powerhouse of the cell?",
    "reference_answer": "The mitochondria is the powerhouse of the cell. It generates ATP through cellular respiration via the Krebs cycle and electron transport chain.",
    "student_answer": "Mitochondria produces energy for the cell in the form of ATP."
  }'
```

**Sample response `200`**

```json
{
  "score": 7.5,
  "explanation": "The student correctly identifies mitochondria as the powerhouse of the cell and mentions ATP production. However, the answer omits specific mechanisms (Krebs cycle and electron transport chain).",
  "correct_concepts": ["Mitochondria is the powerhouse of the cell", "ATP production"],
  "missing_concepts": ["Krebs cycle", "Electron transport chain", "Cellular respiration mechanism"],
  "incorrect_concepts": []
}
```

**Error responses**

| Code | Cause |
|---|---|
| `422 Unprocessable Content` | Missing or empty required fields |
| `502 Bad Gateway` | LLM call failed (network error, quota exceeded, etc.) |

---

## API Reference — Phase 2

### `POST /generate`

Generate original exam questions from an uploaded previous-year PDF paper.

**Request** — `multipart/form-data`

| Field | Type | Required | Default | Description |
|---|---|---|---|---|
| `file` | `File` | ✅ | — | Past-paper PDF file (max 10 MB) |
| `topic` | `string` | ❌ | `""` | Optional topic filter |
| `count` | `integer` | ❌ | `5` | Number of questions (1–20) |
| `difficulty` | `easy\|medium\|hard` | ❌ | `medium` | Target difficulty |

**Sample request**

```bash
curl -X POST http://127.0.0.1:8000/generate \
  -F "file=@paper.pdf" \
  -F "topic=Mechanics" \
  -F "count=3" \
  -F "difficulty=medium"
```

**Sample response `200`**

```json
{
  "count": 3,
  "pattern_summary": "Mechanics and Kinematics dominate; questions focus on problem solving and conceptual definitions.",
  "questions": [
    {
      "question": "A car of mass 1200 kg accelerates from rest to 20 m/s in 8 seconds. Calculate the net force acting on it.",
      "answer": "Using F = ma: a = (20-0)/8 = 2.5 m/s². F = 1200 × 2.5 = 3000 N.",
      "topic": "Mechanics",
      "difficulty": "medium",
      "marks": 4,
      "question_type": "problem-solving",
      "marking_notes": "Award marks for formula, substitution, and final value with unit."
    }
  ]
}
```

**Error responses**

| Code | Cause |
|---|---|
| `415 Unsupported Media Type` | Non-PDF file uploaded |
| `413 Request Entity Too Large` | File exceeds 10 MB |
| `422 Unprocessable Content` | Missing required fields or empty file |
| `502 Bad Gateway` | LLM call or PDF parsing failed |

---

## Testing

```bash
uv run pytest
```

All tests mock the LLM — no API credits are consumed and the suite is fully
deterministic.

```
tests/test_evaluate.py — 13 tests
  TestEvaluateValidRequests   — happy-path, score/schema correctness
  TestEvaluateInputValidation — 422 on missing/empty fields
  TestEvaluateErrorHandling   — 502 on LLM failure
  TestHealthEndpoint          — /health liveness

tests/test_generate.py — 14 tests
  TestGenerateValidRequests   — happy-path, schema, multi-file, filters
  TestGenerateInputValidation — 422/415 on bad input or non-PDF
  TestGenerateErrorHandling   — 502 on LLM failure, 422 on bad PDF
```

---

## AI Model / API Choice

**Provider:** [OpenRouter](https://openrouter.ai) — single API key gives access
to dozens of models (OpenAI, Anthropic, Google, Meta, etc.) with unified
rate-limiting and cost tracking. Ideal for a challenge submission where the
grader may not have access to every provider.

**Default model:** `google/gemini-2.5-pro` — strong semantic reasoning,
supports JSON-schema structured output, low latency.

**Why semantic LLM evaluation (not keyword matching)?**  
Keyword matching fails for paraphrasing, abbreviations, and multilingual answers.
An LLM evaluates _meaning_, which is what a human teacher would do.

---

## Architecture

```
POST /evaluate
      │
      ▼
app/routers/evaluate.py      ← FastAPI route, Pydantic validation
      │
      ▼
app/services/evaluator.py    ← single structured LLM call (thread-pool executor)
      │
      ├─► Strategy 1: with_structured_output(_LLMEvalResult)
      └─► Strategy 2: plain completion + regex JSON extraction (fallback)
      │
      ▼
app/core/llm.py              ← ChatOpenAI → OpenRouter
app/core/config.py           ← pydantic-settings (.env)

POST /generate
      │
      ▼
app/routers/generate.py      ← multipart PDF upload, form param validation
      │
      ▼
app/services/pdf.py          ← pypdf text extraction (shared utility)
      │
      ▼
app/services/generator.py    ← LangGraph flow (thread-pool executor)
      │
      ├─► Node 1: extract_patterns  (topics, question types, difficulty signals)
      ├─► Node 2: generate_questions (structured LLM → _GeneratedSet)
      └─► Conditional retry (max 1) if question count < requested
      │
      ▼
app/core/llm.py + app/core/config.py
```

---

## Known Limitations

- `/evaluate` — single-turn; no iterative refinement or conversation history.
- `/generate` — PDF must contain extractable text (scanned image-only PDFs not yet supported).
- `/generate` — LangGraph retry is capped at 1 to limit cost; very large `count` values may return fewer questions than requested.
- No rate-limit retry logic — a busy OpenRouter key surfaces as 502.

## Suggested Future Improvements

- Per-subject prompt templates for `/evaluate` (Phase 4 bonus).
- Duplicate/similarity detection for `/generate` (Phase 4 bonus).
- OCR support for scanned PDFs in `/generate` (shared with Phase 3).
- Async OpenRouter client (avoid thread-pool overhead).
- Structured logging + request tracing (e.g. OpenTelemetry).
- Auth middleware for production deployment.
