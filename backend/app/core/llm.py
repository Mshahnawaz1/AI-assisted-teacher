from langchain_openai import ChatOpenAI

from app.core.config import settings


def get_llm() -> ChatOpenAI:
    """Return a LangChain ChatOpenAI client wired to OpenRouter."""
    return ChatOpenAI(
        model=settings.openrouter_model,
        openai_api_key=settings.openrouter_api_key,  # type: ignore[arg-type]
        openai_api_base=settings.openrouter_base_url,
        temperature=0,
    )
