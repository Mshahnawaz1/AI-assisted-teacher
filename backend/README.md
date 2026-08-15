# AI Coding Challenge — Backend

Integrated FastAPI backend for the AI & Software Engineering Coding Challenge.
Implements three endpoints across Phases 1–3 (see [PROGRESS.md](PROGRESS.md) for current status).

---

## Phase 1 — `/evaluate` (AI Question Evaluator) ✅

Scores a student's answer against a reference answer on a 0–10 scale using
semantic LLM reasoning (not keyword matching).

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
  "explanation": "The student correctly identifies mitochondria as the powerhouse of the cell and mentions ATP production, which are the core facts. However, the answer omits the specific mechanisms (Krebs cycle and electron transport chain) that the reference answer includes, making it less complete.",
  "correct_concepts": [
    "Mitochondria is the powerhouse of the cell",
    "ATP production"
  ],
  "missing_concepts": [
    "Krebs cycle",
    "Electron transport chain",
    "Cellular respiration mechanism"
  ],
  "incorrect_concepts": []
}
```

**Error responses**

| Code | Cause |
|---|---|
| `422 Unprocessable Entity` | Missing or empty required fields |
| `502 Bad Gateway` | LLM call failed (network error, quota exceeded, etc.) |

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
Keyword matching fails for paraphrasing ("mitochondria makes energy" ≠
"ATP synthesis"), abbreviations, and multilingual answers. An LLM evaluates
_meaning_, which is what a human teacher would do.

---

## Architecture

```
POST /evaluate
      │
      ▼
app/routers/evaluate.py      ← FastAPI route, Pydantic validation
      │
      ▼
app/services/evaluator.py    ← business logic, runs in thread-pool executor
      │
      ├─► Strategy 1: LangChain with_structured_output(_LLMEvalResult)
      │     (models that support JSON-schema / tool-calling)
      │
      └─► Strategy 2: plain completion + regex JSON extraction
            (fallback for open-weight models without JSON-schema support)
      │
      ▼
app/core/llm.py              ← ChatOpenAI → OpenRouter
app/core/config.py           ← pydantic-settings (.env)
```

---

## Known Limitations

- Single-turn evaluation — no conversation history or iterative refinement.
- Score calibration depends entirely on the chosen LLM; a different model may
  produce different score distributions for the same answer.
- No rate-limit retry logic yet — a busy OpenRouter key will surface as a 502.

## Suggested Future Improvements

- Per-subject prompt templates (Phase 4 bonus): math, science, English, general.
- Confidence / uncertainty score alongside the main score.
- Async OpenRouter client (avoid thread-pool overhead).
- Structured logging + request tracing (e.g. OpenTelemetry).
- Auth middleware for production deployment.
