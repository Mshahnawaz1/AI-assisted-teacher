"""
This is the entry point to the application.
Run:
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000  
uv run uvicorn app.main:app --reload

"""

from fastapi import FastAPI

from app.routers import evaluate
# from app.core.config 

app = FastAPI(
    title="AI Coding Challenge API",
    description=(
        "Integrated FastAPI backend for the AI & Software Engineering Coding Challenge.\n\n"
        "**Phase 1** — `/evaluate`: AI-powered student answer evaluator.\n"
    ),
    version="0.1.0",
)

app.include_router(evaluate.router)


@app.get("/health", tags=["health"])
async def health() -> dict[str, str]:
    """Simple liveness check."""

    return {"status": "ok"}
