# AI Coding Challenge - Backend

This project implements the backend for the AI & Software Engineering Coding Challenge.

## Current State
- **Phase 1** is complete: `/evaluate` endpoint for AI Question Evaluator.

## Setup and Run Instructions

### Prerequisites
- Python 3.13+
- `uv` (Fast Python package and project manager)

### Installation
```bash
# Clone the repository and cd into backend directory
# (assuming you are in the backend directory)

# Install dependencies using uv
uv sync
```

### Environment Variables
Create a `.env` file in the root directory (where `pyproject.toml` is located) with the following content:

```env
OPENROUTER_API_KEY="your-openrouter-api-key"
LLM_MODEL="google/gemini-2.5-pro" # Or your preferred model
```

### Running the API
Start the FastAPI application using uvicorn:
```bash
uv run uvicorn app.main:app --reload
```
The API will be available at `http://127.0.0.1:8000`. 
API documentation (Swagger UI) is available at `http://127.0.0.1:8000/docs`.

### Testing
Run the test suite with:
```bash
uv run pytest
```
Tests use a mocked LLM to avoid burning API credits and ensure deterministic results.
