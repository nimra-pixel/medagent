"""
Application settings - supports both Groq (free) and Anthropic.
"""
import os
from functools import lru_cache
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # --- LLM Provider: "groq" (free) or "anthropic" ---
    LLM_PROVIDER: str = "groq"

    # Groq (free) - get key at console.groq.com
    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = "llama-3.3-70b-versatile"   # best free model on Groq

    # Anthropic (paid fallback)
    ANTHROPIC_API_KEY: str = ""
    ANTHROPIC_MODEL: str = "claude-sonnet-4-20250514"

    # PubMed / NCBI (free - just needs your email)
    NCBI_EMAIL: str = "medagent@example.com"
    NCBI_API_KEY: str = ""

    # OpenFDA (free, no key needed for basic use)
    OPENFDA_API_KEY: str = ""

    # Shared
    MEDAGENT_MAX_TOKENS: int = 4096
    MEDAGENT_TEMPERATURE: float = 0.1
    VECTOR_STORE_PATH: str = "./data/vector_store"
    GUIDELINES_PATH: str = "./data/guidelines"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"

    @property
    def MEDAGENT_MODEL(self) -> str:
        return self.GROQ_MODEL if self.LLM_PROVIDER == "groq" else self.ANTHROPIC_MODEL


@lru_cache()
def get_settings() -> Settings:
    return Settings()
