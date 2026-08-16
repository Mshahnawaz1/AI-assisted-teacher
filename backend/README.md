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

## Phase 3 — `/analyze` (Spelling Error Detection & Annotation) ✅

Accepts a PDF, PNG, or JPG document; runs OCR (RapidOCR) + rule-based
spellchecking (pyspellchecker); highlights errors; returns structured error list
and a base64-encoded annotated document — **no LLM required**.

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

## API Reference — Phase 3

### `POST /analyze`

Detect spelling errors in a PDF, PNG, or JPG document, annotate the original,
and return a structured error report.

**Request** — `multipart/form-data`

| Field | Type | Required | Description |
|---|---|---|---|
| `file` | `File` | ✅ | PDF, PNG, or JPG document (max 20 MB) |

**Sample request**

```bash
# PNG image
curl -X POST http://127.0.0.1:8000/analyze \
  -F "file=@scan.png"

# PDF document
curl -X POST http://127.0.0.1:8000/analyze \
  -F "file=@essay.pdf"
```

**Sample response `200`**

```json
{
  "format": "pdf",
  "total_words": 312,
  "error_count": 3,
  "errors": [
    {
      "incorrect_word": "teh",
      "clean_word": "teh",
      "suggestions": ["the", "ten", "tea"],
      "page": 1,
      "location": {"x_min": 72.0, "y_min": 100.0, "x_max": 92.5, "y_max": 115.0}
    }
  ],
  "annotated_doc_b64": "<base64-encoded PDF or PNG bytes>"
}
```

**Decoding the annotated document**

```python
import base64, pathlib
data = response.json()
raw = base64.b64decode(data["annotated_doc_b64"])
pathlib.Path(f"annotated.{data['format']}").write_bytes(raw)
```

**Error responses**

| Code | Cause |
|---|---|
| `400 Bad Request` | Empty file or unreadable content |
| `413 Request Entity Too Large` | File exceeds 20 MB |
| `415 Unsupported Media Type` | Format is not PDF, PNG, or JPG |
| `500 Internal Server Error` | OCR or annotation processing failure |

---

## Testing

```bash
uv run pytest
```

All tests mock the LLM and OCR engine — no API credits are consumed and the
suite is fully deterministic.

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

tests/test_analyze.py — 26 tests
  TestGetFileFormat           — pdf/png/jpg/jpeg/unsupported detection
  TestCleanToken              — punctuation stripping, digit/caps/special filters
  TestEstimateWordBoxes       — word count, key presence, page propagation
  TestFindSpellingErrors      — misspelling detection, correct words, filters
  TestAnalyzeEndpoint         — HTTP 200 for PNG/PDF, base64 validity,
                                415 unsupported, 400 empty, schema conformance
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

**Why rule-based spellcheck for `/analyze` (not LLM)?**  
A rule-based checker (pyspellchecker) is fast, cheap, deterministic, and
requires zero API calls. The LLM is reserved for the Phase 4 bonus disambiguation
step (names vs. typos).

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
      ├─► Node 1: extract_questions  (per-question extraction + metadata)
      ├─► Node 2: analyze_patterns   (recurring topics, frequency, difficulty)
      ├─► Node 3: generate_questions (raw question text, conditional retry ×1)
      └─► Node 4: assign_answers     (model answers + marking notes)
      │
      ▼
app/core/llm.py + app/core/config.py

POST /analyze
      │
      ▼
app/routers/analyze.py         ← multipart upload, format/size guards
      │
      ▼
app/services/ocr_spellcheck.py ← pipeline (thread-pool executor)
      │
      ├─► RapidOCR             → word tokens + bounding boxes per page
      ├─► pyspellchecker       → misspelling detection + candidate suggestions
      └─► PyMuPDF / Pillow     → highlight annotations on PDF / image
      │
      ▼
AnalyzeResponse (errors list + base64-encoded annotated document)
```

---

## Known Limitations

- `/evaluate` — single-turn; no iterative refinement or conversation history.
- `/generate` — PDF must contain extractable text (scanned image-only PDFs not yet supported).
- `/generate` — LangGraph retry is capped at 1 to limit cost; very large `count` values may return fewer questions than requested.
- `/analyze` — word-box coordinates are estimated by proportional character position (RapidOCR returns line-level polygons); accuracy degrades on non-monospaced fonts.
- `/analyze` — pyspellchecker uses a frequency-based English dictionary; domain-specific terms and proper nouns are flagged as errors (Phase 4 bonus will add disambiguation).
- No rate-limit retry logic — a busy OpenRouter key surfaces as 502.

## Suggested Future Improvements

- Per-subject prompt templates for `/evaluate` (Phase 4 bonus).
- Duplicate/similarity detection for `/generate` (Phase 4 bonus).
- Name/abbreviation/technical-term disambiguation for `/analyze` (Phase 4 bonus).
- Async OpenRouter client (avoid thread-pool overhead).
- Structured logging + request tracing (e.g. OpenTelemetry).
- Auth middleware for production deployment.
