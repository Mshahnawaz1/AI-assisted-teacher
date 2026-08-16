# AGENTS.md — AI & Software Engineering Coding Challenge

This file is the **stable reference spec** for any coding agent working on this project — tech stack, structure, and functional requirements. It does not change as work progresses.

For **current status** — which phase is active, what's done, what's pending — see `PROGRESS.md`. Read both files before making changes. Build strictly in the phases described below — do not scaffold or implement future phases early. Update `PROGRESS.md` (not this file) at the end of every task/phase.

---

## 1. Project Overview
This project helps students in their learning by evaluating their answers, generating new questions based on PYQs, and analyze an input images for spelling error detection and annotation.

The overview of the endpoints exposed are followings:

| Endpoint | Challenge | Purpose |
|---|---|---|
| `POST /evaluate` | Challenge 1 — AI Question Evaluator | Score a student's answer against a question + reference answer |
| `POST /generate` | Challenge 2 — AI Question Generator | Generate new exam questions from uploaded previous-year PDF papers |
| `POST /analyze` | Challenge 3 — Spelling Error Detection & Annotation | Detect spelling errors in an uploaded PDF/image and return an annotated version |

A frontend will be built later, after all three endpoints work. Do not build frontend code unless explicitly instructed.

---

## 2. Tech Stack

- **Language/Framework:** Python, FastAPI
- **Dependency management:** `uv` (single `pyproject.toml` / `uv.lock`)
- **LLM provider:** OpenRouter, Gemini (to be added later)
- **Agent orchestration:** LangChain for single-call structured outputs; LangGraph only where a genuine multi-step/looping flow is needed (see Section 4 — mainly the generator's duplicate-check loop)
- **Testing:** `pytest` + FastAPI `TestClient`;
- **Structured output contract:** every endpoint's request/response is a Pydantic model — LLM calls should use structured output (e.g. `with_structured_output` / tool-calling), not free-text parsing

---

## 3. Project Structure
 
```
app/
  main.py                # FastAPI app instantiation, router registration
  core/
    config.py             # settings (OpenRouter key, model name, etc. via pydantic-settings)
    llm.py                 # shared LLM client setup
  routers/
    evaluate.py            # /evaluate route
    generate.py            # /generate route
    analyze.py              # /analyze route
  schemas/
    schema.py            # request/response Pydantic models for endpoints(/evaluator, /generator, /annotator)
  services/
    evaluator.py            # Challenge 1 working logic
    generator.py             # Challenge 2 working logic (PDF parsing + LangGraph loop)
    ocr_spellcheck.py        # Challenge 3 working logic (OCR + spellcheck + annotation)
    pdf.py                    # shared PDF loading utility (used by generate + analyze)
tests/
  test_evaluate.py
  test_generate.py
  test_analyze.py
README.md                    # setup, dependencies, run instructions — update after each phase
```
 
Only create the files relevant to the current phase (see Section 5). Don't pre-create empty stubs for later phases.
 
---
 
## 4. Per-Challenge Functional Spec
 
### Challenge 1 — `/evaluate` (AI Question Evaluator)
**Core requirements:**
- Accept `question`, `reference_answer`, `student_answer`.
- Evaluate for correctness, relevance, completeness, clarity.
- Return a score (0–10 scale), short explanation, list of correct/missing/incorrect concepts.
- Use semantic reasoning (LLM), not keyword matching.
- Validate input, handle errors gracefully (empty fields, LLM failure).
**Bonus (build only after core works, in the bonus phase):**
- Different evaluation criteria/prompts per subject type: mathematics, science, English, general/descriptive. Implement as prompt-template routing based on a `subject` field — no agentic behavior needed.
**Implementation note:** single structured LLM call is sufficient. No LangGraph needed here.
 
---
 
### Challenge 2 — `/generate` (AI Question Generator from Previous-Year Papers)
**Core requirements:**
- Accept one or more uploaded **PDF** past-paper files (PDF only for now — other formats are a future upgrade, out of scope now).
- Extract questions, topics, marks, question types, difficulty where possible.
- Identify recurring topics/patterns across the papers.
- Generate new questions — not copies of the source questions.
- Accept parameters: subject, class/level, topic, number of questions, difficulty.
- Generate answers/marking schemes where appropriate.
- Return generated questions in structured JSON.
**Bonus (build only after core works):**
- Detect duplicate/highly similar generated questions and auto-replace them (embedding similarity check).
**Implementation note:** this is the one endpoint where a LangGraph loop is justified: extract patterns → generate candidates → check duplicates/similarity → regenerate rejected ones → return final set. Keep the loop bounded (e.g. max N retries) to avoid runaway cost.
 
---
 
### Challenge 3 — `/analyze` (Spelling Error Detection & PDF/Image Annotation)
**Core requirements:**
- Accept a PDF, JPG, or PNG document.
- OCR extraction for images/scanned PDFs.
- Detect likely spelling errors with context awareness.
- Highlight each error on the document.
- Return suggested corrections.
- Produce an annotated PDF/image preserving the original layout as much as possible.
- Return a list of `{incorrect_word, suggestion, page/location}`.
- Single request/response cycle — no need to persist uploaded/annotated files between requests for now.
**Bonus (build only after core works):**
- Distinguish genuine spelling errors from names, abbreviations, technical terms, intentionally unusual words.
**Implementation note:** don't route the core spellcheck through an LLM — use a rule-based spellchecker (e.g. `pyspellchecker` or `symspellpy`) for detection; only use the LLM for the bonus disambiguation step (deciding whether a flagged "error" is actually a name/technical term). This keeps the core cheap and fast.
 
---
 
## 5. Build Phases — follow strictly in order
 
Do not start a phase until the previous one is confirmed working. Do not touch a completed phase's code in a later phase unless there's a genuine shared-utility reason (e.g. extracting `services/pdf.py` when Phase 3 needs the same PDF loading Phase 2 already has) — flag this explicitly rather than refactoring silently.
 
1. **Phase 1 — Core `/evaluate` only.** FastAPI skeleton, uv setup, OpenRouter/LangChain wiring, `/evaluate` core requirements, basic tests. No other endpoints, no bonus features.
2. **Phase 2 — Core `/generate` only.** PDF parsing, question generation, LangGraph loop for pattern extraction → generation. No bonus (duplicate detection) yet.
3. **Phase 3 — Core `/analyze` only.** OCR, rule-based spellcheck, annotation output. No bonus (name/term disambiguation) yet.
4. **Phase 4 — Bonus features for all three**, in the same order (evaluate → generate → analyze bonuses).
5. **Phase 5 — Frontend.** Only after Phases 1–4 are complete and verified.
After each phase: update `README.md` with what's implemented, how to run/test it, and any new dependencies or env vars.
 
---
 
## 6. Submission Requirements (apply to the final deliverable, not each phase)
 
- Source code in a Git repo (or ZIP).
- README: setup, dependencies, configuration, run instructions.
- Architecture/flow diagram of main components.
- API documentation for backend endpoints.
- Sample input and output per endpoint.
- At least 5 meaningful test cases total.
- Short written explanation of the AI model/API chosen and why.
- Known limitations and suggested future improvements.

---

## 7. Coding Conventions (follow in every phase)

These rules apply to every file you create or modify. They are non-negotiable and must be enforced consistently across all phases.

### File headers
- Every Python file **must** start with a one-line module docstring (or a short multi-line one) that describes what the file does and why it exists.
  ```python
  """Shared PDF text-extraction utility used by the generator and analyzer."""
  ```
- Do not add author names, dates, or boilerplate copyright blocks.

### Imports
- Group imports in three blocks separated by a blank line: stdlib → third-party → local (`app.*`).
- Use `from __future__ import annotations` at the top of every file that uses type hints (enables PEP 604 union syntax on Python 3.10+).
- Never use wildcard imports (`from module import *`).

### Naming
- Module / file names: `snake_case.py`.
- Classes: `PascalCase`. Pydantic models follow the same rule.
- Private/internal symbols (not exported): prefix with a single underscore (`_node_extract`, `_LLMEvalResult`).
- Constants: `UPPER_SNAKE_CASE`.

### Functions and classes
- Every public function and class **must** have a docstring. Private helpers need one only if their purpose isn't obvious from the name.
- Prefer small, single-responsibility functions. If a function exceeds ~40 lines, consider splitting it.
- Async functions that shell out to synchronous LangChain / LangGraph calls must use `asyncio.get_event_loop().run_in_executor(None, fn)` — never `asyncio.run()` inside an async context.

### Pydantic models
- Define separate models for LLM-internal use (prefix with `_`) and public API use (no prefix).
- Always provide a `Field(...)` with a `description=` for every field that appears in an API response — Swagger picks this up.
- Use `default_factory=list` for list fields, not `default=[]`.

### Error handling
- Routers catch exceptions and map them to appropriate HTTP codes:
  - `ValueError` from the service layer → `422 Unprocessable Content`
  - Unexpected / LLM errors → `502 Bad Gateway`
  - Wrong file type → `415 Unsupported Media Type`
  - File too large → `413 Request Entity Too Large`
- Service layer raises `ValueError` for predictable user-input problems (empty PDF, no text). All other exceptions propagate naturally to the router.

### Prompts
- Keep prompts as module-level constants (`_SYSTEM_PROMPT`, `_HUMAN_TEMPLATE`).
- Instruct the LLM to respond with JSON only — "no markdown, no prose outside the JSON".
- Always use `with_structured_output(PydanticModel)` as the primary strategy; fall back to manual JSON extraction only when necessary (as in the evaluator).

### LangGraph
- Use LangGraph only where a genuine multi-step loop is needed (currently: `/generate`).
- Always define a `_GraphState(TypedDict)` for graph state — no untyped dicts.
- Name nodes descriptively: `extract`, `generate`, not `node1`, `step_a`.
- Cap retries with a constant (`_MAX_RETRIES`) so the graph can never loop indefinitely.

### Tests
- All LLM calls **must** be mocked. No real API calls in tests.
- Patch at the router level (`app.routers.<module>.<function>`) so the test exercises the full HTTP stack.
- Group tests in classes: `TestXxxValidRequests`, `TestXxxInputValidation`, `TestXxxErrorHandling`.
- Every test has a one-line docstring explaining what it asserts.

### Comments
- Prefer descriptive names over explanatory comments.
- Use section separator comments (`# ── Section name ──`) to divide large files into logical blocks. Keep them consistent with the existing style.
- Do not leave `TODO`, `FIXME`, or commented-out code in committed files.

### Dependencies
- Add new packages with `uv add <package>` — never edit `pyproject.toml` by hand.
- Use the project virtual environment (`uv run ...`) for all commands.