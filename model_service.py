"""Provider-specific model adapters behind one shared call interface."""
from __future__ import annotations

import os
import re
from typing import Optional

# Reasoning models (for example Qwen 3 on Groq with reasoning_format=raw) can put
# their hidden reasoning inside <think> tags in the answer text. That text would
# fail the citation check, so it is removed before the answer is checked.
_THINK = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)
MAX_OUTPUT_TOKENS = 1024


def strip_reasoning(text: str) -> str:
    text = _THINK.sub("", text)
    # A cut-off reasoning block has no closing tag.
    if "<think>" in text.lower():
        text = text[: text.lower().index("<think>")]
    return text.strip()


def get_provider_key(provider: str, default_provider: str) -> Optional[str]:
    provider_key_names = {
        "groq": "GROQ_API_KEY",
        "openai": "OPENAI_API_KEY",
        "anthropic": "ANTHROPIC_API_KEY",
        "gemini": "GEMINI_API_KEY",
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
    if provider not in {"groq", "openai", "anthropic", "gemini", "openai_compatible"}:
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
            max_tokens=MAX_OUTPUT_TOKENS,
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
        "gemini": "https://generativelanguage.googleapis.com/v1beta/openai/",
    }
    base_url = base_urls.get(provider)
    if provider == "openai_compatible":
        base_url = os.getenv("LLM_BASE_URL", "").strip()
        if not base_url:
            raise RuntimeError("Set LLM_BASE_URL for the OpenAI-compatible provider.")

    token_limit = (
        {"max_tokens": MAX_OUTPUT_TOKENS}
        if provider == "gemini"
        else {"max_completion_tokens": MAX_OUTPUT_TOKENS}
    )
    response = OpenAI(api_key=api_key, base_url=base_url).chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        **token_limit,
    )
    answer = strip_reasoning(response.choices[0].message.content or "")
    if not answer:
        raise RuntimeError(f"{provider} returned an empty response.")
    return answer
