"""Shared Gemini chat model factory (Phase 3 Gemini upgrade, docs/plan.md Section 1a)."""

from langchain_google_genai import ChatGoogleGenerativeAI

from src.config import GEMINI_API_KEY, GEMINI_MODEL


def get_llm(model: str | None = None) -> ChatGoogleGenerativeAI:
    """Returns a configured Gemini chat model. Raises if no API key is set,
    rather than silently returning something that would fail on first use."""
    if not GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY must be configured to use live Gemini calls")
    return ChatGoogleGenerativeAI(model=model or GEMINI_MODEL, google_api_key=GEMINI_API_KEY)
