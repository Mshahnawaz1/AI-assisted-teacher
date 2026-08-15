# PROGRESS.md — Task Tracker

This file tracks live status. It changes constantly as work happens — the stable spec lives in `AGENTS.md`, refer there for full requirements. Update this file at the end of every task or phase: check off completed items, update "Current Status," and log any deviations.

---

## Current Status

**Active phase:** Phase 1 — Core `/evaluate` (in review)
**Last updated:** 2026-08-16

---

## Change Log

| Date | Change |
|---|---|
| 2026-08-16 | Phase 1 initial build: FastAPI skeleton, LangChain/OpenRouter wiring, `/evaluate` endpoint, schemas, tests |
| 2026-08-16 | Fix: `config.py` field names aligned with `.env` (`openrouter_model`, `openrouter_base_url`); added `extra="ignore"` |
| 2026-08-16 | Fix: `score` type changed `int` → `float` in `EvaluateResponse` |
| 2026-08-16 | Fix: `llm.py` reads `base_url` and `model` from settings instead of hardcoding |
| 2026-08-16 | Fix: `evaluator.py` wraps sync LangChain call in `run_in_executor` to avoid blocking event loop |
| 2026-08-16 | Fix: tests rewritten — mock at router boundary via `AsyncMock`; expanded from 3 → 9 cases |

---

## Phase 1 — Core `/evaluate` (Challenge 1)
- [x] FastAPI project skeleton set up with `uv`
- [x] OpenRouter + LangChain client wiring (`core/llm.py`, `core/config.py`)
- [x] `POST /evaluate` route accepting question, reference_answer, student_answer
- [x] Structured LLM evaluation call (score, explanation, correct/missing/incorrect concepts)
- [x] Pydantic request/response schemas
- [x] Input validation + graceful error handling
- [x] Tests written (LLM mocked) — 9 test cases, all passing
- [x] README updated with Phase 1 setup/run instructions

## Phase 2 — Core `/generate` (Challenge 2)
- [ ] PDF upload handling (PDF only)
- [ ] Question/topic/marks/difficulty extraction from past papers
- [ ] Pattern identification across papers
- [ ] LangGraph flow: extract patterns → generate → (bounded retry loop)
- [ ] `POST /generate` route accepting subject, level, topic, count, difficulty
- [ ] Answer/marking scheme generation where appropriate
- [ ] Structured JSON response
- [ ] Tests written (LLM mocked)
- [ ] README updated with Phase 2 setup/run instructions

## Phase 3 — Core `/analyze` (Challenge 3)
- [ ] PDF/JPG/PNG upload handling
- [ ] OCR extraction wired up
- [ ] Rule-based spellcheck (e.g. pyspellchecker/symspellpy)
- [ ] Error highlighting on document
- [ ] Annotated PDF/image output preserving layout
- [ ] `{incorrect_word, suggestion, location}` list returned
- [ ] Tests written
- [ ] README updated with Phase 3 setup/run instructions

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

---

## Known Issues / Blockers

- None.