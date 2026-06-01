"""
LLM factory — returns ChatGroq or ChatAnthropic based on config.
Single import used by all agents.
"""
from functools import lru_cache
from utils.config import get_settings


def get_llm(temperature: float = None):
    """Return configured LLM instance."""
    settings = get_settings()
    temp = temperature if temperature is not None else settings.MEDAGENT_TEMPERATURE

    if settings.LLM_PROVIDER == "groq":
        from langchain_groq import ChatGroq
        return ChatGroq(
            model=settings.GROQ_MODEL,
            temperature=temp,
            max_tokens=settings.MEDAGENT_MAX_TOKENS,
            groq_api_key=settings.GROQ_API_KEY,
        )
    else:
        from langchain_anthropic import ChatAnthropic
        return ChatAnthropic(
            model=settings.ANTHROPIC_MODEL,
            temperature=temp,
            max_tokens=settings.MEDAGENT_MAX_TOKENS,
            anthropic_api_key=settings.ANTHROPIC_API_KEY,
        )
