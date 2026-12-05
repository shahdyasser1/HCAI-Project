"""Provider-specific model adapters behind one shared call interface."""
from __future__ import annotations

import os
from typing import Optional


def get_provider_key(provider: str, default_provider: str) -> Optional[str]:
    provider_key_names = {
        "groq": "GROQ_API_KEY",
        "openai": "OPENAI_API_KEY",
        "anthropic": "ANTHROPIC_API_KEY",
        "openai_compatible": "OPENAI_COMPATIBLE_API_KEY",
    }
    provider_key = os.getenv(provider_key_names.get(provider, ""))
    if provider_key:
        return provider_key
    # A generic key is valid only for the configured default provider.
    return os.getenv("LLM_API_KEY") if provider == default_provider else None


def call_model(
    system: str,
    user: str,
    model: str,
    provider: str,
    default_provider: str,
) -> str:
    """Call the chosen service; credentials and endpoints remain backend-only."""
    if provider not in {"groq", "openai", "anthropic", "openai_compatible"}:
        raise RuntimeError("Choose a supported AI provider.")
    api_key = get_provider_key(provider, default_provider)
    if not api_key:
        raise RuntimeError("Add an API key for the selected provider to the backend environment.")
    if not model.strip():
        raise RuntimeError("Enter a model ID for the selected provider.")

    if provider == "anthropic":
        import anthropic

        response = anthropic.Anthropic(api_key=api_key).messages.create(
            model=model,
            max_tokens=600,
            system=system,
            messages=[{"role": "user", "content": user}],
        )
        answer = "".join(
            block.text for block in response.content
            if getattr(block, "type", None) == "text"
        )
        if not answer:
            raise RuntimeError("Anthropic returned an empty response.")
        return answer

    from openai import OpenAI

    base_urls = {
        "groq": "https://api.groq.com/openai/v1",
        "openai": "https://api.openai.com/v1",
    }
    base_url = base_urls.get(provider)
    if provider == "openai_compatible":
        base_url = os.getenv("LLM_BASE_URL", "").strip()
        if not base_url:
            raise RuntimeError("Set LLM_BASE_URL for the OpenAI-compatible provider.")

    response = OpenAI(api_key=api_key, base_url=base_url).chat.completions.create(
        model=model,
        max_completion_tokens=600,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    )
    answer = response.choices[0].message.content
    if not answer:
        raise RuntimeError(f"{provider} returned an empty response.")
    return answer
