"""Entry point for the AI Coding Challenge API.

Run with:
    uv run uvicorn app.main:app --reload
    uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
"""

from fastapi import FastAPI

from app.routers import analyze, evaluate, generate

app = FastAPI(
    title="AI Coding Challenge API",
    description=(
        "Integrated FastAPI backend for the AI & Software Engineering Coding Challenge.\n\n"
        "**Phase 1** — `/evaluate`: AI-powered student answer evaluator.\n"
        "**Phase 2** — `/generate`: Exam question generator from past-paper PDFs.\n"
        "**Phase 3** — `/analyze`: Spelling error detection & document annotation.\n"
    ),
    version="0.3.0",
)

app.include_router(evaluate.router)
app.include_router(generate.router)
app.include_router(analyze.router)


@app.get("/health", tags=["health"])
async def health() -> dict[str, str]:
    """Simple liveness check."""
    return {"status": "ok"}

