"""Environment-backed application configuration.

Keep provider defaults and environment parsing in one place so the API and model
adapter agree about which provider owns the generic LLM_API_KEY.
"""
from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()

PROVIDERS = ["groq", "openai", "anthropic", "gemini", "openai_compatible"]

MODEL_CATALOG = {
    "groq": [
        "qwen/qwen3.8-27b",
        "openai/gpt-oss-20b",
        "openai/gpt-oss-120b",
        "llama-3.3-70b-versatile",
        "llama-3.1-8b-instant",
    ],
    "openai": ["gpt-6-luna", "gpt-6.1-sol", "gpt-6-astra"],
    "anthropic": [
        "claude-haiku-4-5-20251001",
        "claude-sonnet-4-6",
        "claude-opus-4-6",
    ],
    "gemini": [
        "gemini-3.8-flash",
        "gemini-3.6-flash",
        "gemini-3.5-flash-lite",
    ],
    "openai_compatible": [],
}

DEFAULT_MODELS = {
    "groq": "qwen/qwen3.8-27b",
    "openai": "gpt-6-luna",
    "anthropic": "claude-haiku-4-5-20251001",
    "gemini": "gemini-3.8-flash",
    "openai_compatible": "",
}


@dataclass(frozen=True)
class Settings:
    """Values read once when the application starts."""

    default_provider: str
    default_model: str
    log_level: str

    @classmethod
    def from_environment(cls) -> "Settings":
        provider = os.getenv("LLM_PROVIDER", "groq").strip().lower()
        if provider not in PROVIDERS:
            provider = "groq"

        model = os.getenv("MODEL_NAME", DEFAULT_MODELS[provider]).strip()
        model = model or DEFAULT_MODELS[provider]
        log_level = os.getenv("LOG_LEVEL", "INFO").strip().upper() or "INFO"
        return cls(
            default_provider=provider,
            default_model=model,
            log_level=log_level,
        )


settings = Settings.from_environment()
