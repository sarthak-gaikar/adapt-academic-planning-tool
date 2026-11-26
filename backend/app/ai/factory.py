"""
ADAPT — AI Factory

Provides singleton access to configured LLM and Embedding providers
(Google Gemini / OpenAI / Groq / Anthropic Claude).
"""

from functools import lru_cache
from typing import Optional

from app.ai.claude_provider import ClaudeProvider
from app.ai.gemini_embeddings import GeminiEmbeddingProvider
from app.ai.gemini_provider import GeminiProvider
from app.ai.groq_provider import GroqProvider
from app.ai.llm_provider import EmbeddingProvider, LLMProvider
from app.ai.openai_embeddings import OpenAIEmbeddingProvider
from app.ai.openai_provider import OpenAIProvider
from app.config import get_settings
from app.core.exceptions import LLMError


def get_llm_provider(provider_name: Optional[str] = None) -> LLMProvider:
    """Factory method to get the configured or requested LLM provider instance."""
    settings = get_settings()
    explicit = provider_name is not None and str(provider_name).strip() != ""
    name = (provider_name if explicit else settings.llm_provider or "groq").strip().lower()

    if "gemini" in name:
        return GeminiProvider()
    elif "openai" in name or "chatgpt" in name:
        return OpenAIProvider()
    elif "claude" in name or "anthropic" in name:
        return ClaudeProvider()
    elif "groq" in name or "grok" in name:
        return GroqProvider()

    if explicit:
        raise LLMError(f"Unsupported AI model provider: '{provider_name}'")

    return GroqProvider()


def get_provider_model_name(llm: LLMProvider, fallback: str = "unknown") -> str:
    """Return the active model identifier for a provider instance."""
    return str(getattr(llm, "model", None) or getattr(llm, "model_name", None) or fallback)


@lru_cache()
def get_embedding_provider() -> EmbeddingProvider:
    """Factory method to get the configured Embedding provider instance."""
    settings = get_settings()
    provider_name = (settings.embedding_provider or "gemini").lower()

    if provider_name == "gemini":
        return GeminiEmbeddingProvider()
    elif provider_name == "openai":
        return OpenAIEmbeddingProvider()

    # Default to Gemini
    return GeminiEmbeddingProvider()
