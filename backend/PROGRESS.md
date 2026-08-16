# PROGRESS.md — Task Tracker

This file tracks live status. It changes constantly as work happens — the stable spec lives in `AGENTS.md`, refer there for full requirements. Update this file at the end of every task or phase: check off completed items, update "Current Status," and log any deviations.

---

## Current Status

**Active phase:** Phase 4 — Bonus Features (to do)
**Last updated:** 2026-08-17

---

## Phase 1 — Core `/evaluate` (Challenge 1) ✅
- [x] FastAPI project skeleton set up with `uv`
- [x] OpenRouter + LangChain client wiring (`core/llm.py`, `core/config.py`)
- [x] `POST /evaluate` route accepting question, reference_answer, student_answer
- [x] Structured LLM evaluation call (score, explanation, correct/missing/incorrect concepts)
- [x] Pydantic request/response schemas
- [x] Input validation + graceful error handling
- [x] Tests written, all passing (13 tests)
- [x] README updated with Phase 1 setup/run instructions

## Phase 2 — Core `/generate` (Challenge 2) ✅
- [x] `pypdf` + `langgraph` + `python-multipart` dependencies added
- [x] `services/pdf.py` — canonical PDF extraction module (re-exports from `utils.py`)
- [x] `schemas/generate.py` — 4-node pipeline schemas:
      `_ExtractedQuestion/List` (Node 1), `_TopicPattern`/`_PatternReport` (Node 2),
      `_RawQuestion/List` (Node 3), `_AnsweredQuestion/List` (Node 4),
      updated public `GeneratedQuestion` (adds `marking_notes`) and `GenerateResponse`
      (adds `pattern_summary`)
- [x] `services/generator.py` — 4-node LangGraph flow:
      `extract_questions` → `analyze_patterns` → `generate_questions` → `assign_answers`
      → conditional retry (max 1) back to `generate_questions`
- [x] `routers/generate.py` — `POST /generate` multipart upload (unchanged from initial)
- [x] Router registered in `app/main.py`
- [x] Tests rewritten: 10 mocked tests covering each node in isolation, integrated pipeline, count-cap, HTTP 200, HTTP 415
- [x] README updated with Phase 2 API reference, architecture diagram, test summary

## Phase 3 — Core `/analyze` (Challenge 3) ✅
- [x] PDF/JPG/PNG upload handling (20 MB cap, format guard via extension)
- [x] OCR extraction wired up (RapidOCR → per-word bounding boxes via proportional estimation)
- [x] Rule-based spellcheck (pyspellchecker; skips digits, ALL-CAPS, single chars, special chars)
- [x] Error highlighting on document — PDF: native PyMuPDF highlight annotations; image: PIL red rectangles
- [x] Annotated PDF/image output returned as base64 string in JSON response
- [x] `{incorrect_word, clean_word, suggestions, page, location}` list returned
- [x] 26 tests written and passing (unit + HTTP integration, fully mocked OCR)
- [x] README updated with Phase 3 API reference, architecture, limitations

## Phase 4 — Bonus Features
- [ ] Challenge 1 bonus: subject-specific evaluation criteria (math/science/English/general)
- [ ] Challenge 2 bonus: duplicate/similarity detection + auto-replace
- [ ] Challenge 3 bonus: distinguish real errors from names/abbreviations/technical terms
- [ ] Tests updated for bonus behavior
- [ ] README updated

## Phase 5 — Frontend
- [ ] Not started — begins only after Phases 1–4 complete

---

## Deviations from AGENTS.md spec

- `score` field is `float` (not `int`) — allows LLMs to return partial scores like 7.5.
- Service layer is `async` + `run_in_executor` — keeps FastAPI event loop unblocked.
- `/generate` retry cap is 1 (not configurable yet) — sufficient for cost control.

---

## Known Issues / Blockers

- None.

---

## Change Log

- **2026-08-16** — Phase 1 complete. Implemented `app/core/config.py`, `app/core/llm.py`,
  `app/schemas/evaluate.py`, `app/services/evaluator.py`, `app/routers/evaluate.py`,
  `app/main.py`, `tests/test_evaluate.py`. 13 tests written and passing. README updated.
  Evaluator uses `with_structured_output` with automatic JSON-prompt fallback for
  models that don't support JSON-schema mode (e.g. `inclusionai/ling-3.0-flash`).

- **2026-08-16** — Phase 2 complete. Added `pypdf`, `langgraph`, `python-multipart`.
  Implemented `app/services/pdf.py`, `app/schemas/generate.py`, `app/services/generator.py`,
  `app/routers/generate.py`. 14 tests written and passing. README and PROGRESS updated.
  LangGraph flow: extract_patterns node → generate_questions node → conditional retry edge
  (max 1 pass). PDF text capped at 12 000 chars before LLM call to control token cost.

- **2026-08-16** — Phase 2 refactored to 4-node LangGraph pipeline (user request).
  Node 1 `extract_questions`: Extractor Agent pulls individual questions + topic/marks/type/difficulty.
  Node 2 `analyze_patterns`: Analyst Agent scans extracted Qs → `_PatternReport` with
  recurring topics, frequency, dominant types, difficulty distribution, narrative summary.
  Node 3 `generate_questions`: Generator Agent creates raw question texts (no answers) using
  pattern report + user params; retry edge loops back here if count is short.
  Node 4 `assign_answers`: Answering Agent writes model answers, marks weight, marking notes.
  API response gains `pattern_summary` and `marking_notes` fields.
- **2026-08-16** — Phase 2 updated: changed PYQ input type to a single `UploadFile` (instead of list of bytes).
  Updated `app/routers/generate.py`, `app/services/generator.py`, and `app/services/utils.py`
  to work directly with `UploadFile` streams without loading byte arrays into memory.
- **2026-08-16** — Cleaned up Phase 2: removed `subject` and `level` from input parameters,
  prompts, graph state, and response schemas. Stripped excessive comments and trimmed test suite
  to focus on core pipeline, endpoint integration, error cases, and stream extraction.
- **2026-08-17** — Phase 3 complete. Implemented `app/schemas/analyze.py`,
  `app/services/ocr_spellcheck.py`, `app/routers/analyze.py`. Router registered
  in `app/main.py` (version bumped to 0.3.0). Pipeline: RapidOCR (PDF rendered
  at 150 dpi via PyMuPDF; images passed directly) → proportional word-box
  estimation → pyspellchecker rule-based detection → PyMuPDF highlight
  annotations (PDF) / PIL red-rectangle overlay (image). Annotated document
  returned as base64 in JSON. 26 tests written and passing. README and PROGRESS
  updated.
