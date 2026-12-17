"""Provider-agnostic LLM client. Switch providers purely via environment variables:
AI_PROVIDER = none | openai | groq | openrouter | ollama | anthropic | gemini (plus AI_API_KEY, AI_MODEL, AI_BASE_URL)."""
import logging

import requests
from django.conf import settings

logger = logging.getLogger(__name__)


class LLMError(Exception):
    pass


OPENAI_COMPATIBLE = {
    "openai": ("https://api.openai.com/v1", "gpt-4o-mini", True),
    "groq": ("https://api.groq.com/openai/v1", "llama-3.1-8b-instant", True),
    "openrouter": ("https://openrouter.ai/api/v1", "openai/gpt-4o-mini", True),
    "ollama": ("http://localhost:11434/v1", "llama3.2", False),  # local, no key needed
}


class BaseProvider:
    name = "base"

    def complete(self, system, user, max_tokens=500):
        raise NotImplementedError


class OpenAICompatibleProvider(BaseProvider):
    def __init__(self, name, base_url, model, api_key, timeout):
        self.name, self.base_url, self.model, self.api_key, self.timeout = name, base_url.rstrip("/"), model, api_key, timeout

    def complete(self, system, user, max_tokens=500):
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        body = {"model": self.model, "max_tokens": max_tokens, "temperature": 0.2,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
        try:
            r = requests.post(f"{self.base_url}/chat/completions", json=body, headers=headers, timeout=self.timeout)
            r.raise_for_status()
            return r.json()["choices"][0]["message"]["content"].strip()
        except (requests.RequestException, KeyError, IndexError, ValueError) as exc:
            raise LLMError(f"{self.name} request failed: {type(exc).__name__}") from exc


class AnthropicProvider(BaseProvider):
    name = "anthropic"

    def __init__(self, model, api_key, timeout, base_url=""):
        self.model, self.api_key, self.timeout = model, api_key, timeout
        self.base_url = (base_url or "https://api.anthropic.com").rstrip("/")

    def complete(self, system, user, max_tokens=500):
        headers = {"x-api-key": self.api_key, "anthropic-version": "2023-06-01", "content-type": "application/json"}
        body = {"model": self.model, "max_tokens": max_tokens, "temperature": 0.2, "system": system,
                "messages": [{"role": "user", "content": user}]}
        try:
            r = requests.post(f"{self.base_url}/v1/messages", json=body, headers=headers, timeout=self.timeout)
            r.raise_for_status()
            return "".join(b.get("text", "") for b in r.json()["content"] if b.get("type") == "text").strip()
        except (requests.RequestException, KeyError, ValueError) as exc:
            raise LLMError(f"anthropic request failed: {type(exc).__name__}") from exc


class GeminiProvider(BaseProvider):
    name = "gemini"

    def __init__(self, model, api_key, timeout, base_url=""):
        self.model, self.api_key, self.timeout = model, api_key, timeout
        self.base_url = (base_url or "https://generativelanguage.googleapis.com/v1beta").rstrip("/")

    def complete(self, system, user, max_tokens=500):
        body = {"systemInstruction": {"parts": [{"text": system}]},
                "contents": [{"role": "user", "parts": [{"text": user}]}],
                "generationConfig": {"temperature": 0.2, "maxOutputTokens": max_tokens}}
        try:
            r = requests.post(f"{self.base_url}/models/{self.model}:generateContent", json=body,
                              headers={"x-goog-api-key": self.api_key}, timeout=self.timeout)
            r.raise_for_status()
            return "".join(p.get("text", "") for p in r.json()["candidates"][0]["content"]["parts"]).strip()
        except (requests.RequestException, KeyError, IndexError, ValueError) as exc:
            raise LLMError(f"gemini request failed: {type(exc).__name__}") from exc


def get_provider():
    """Return a configured provider or None (fallback mode)."""
    name = settings.AI_PROVIDER
    if not name or name == "none":
        return None
    key, model, base, timeout = settings.AI_API_KEY, settings.AI_MODEL, settings.AI_BASE_URL, settings.AI_TIMEOUT_SECONDS
    if name in OPENAI_COMPATIBLE:
        d_base, d_model, needs_key = OPENAI_COMPATIBLE[name]
        if needs_key and not key:
            return None
        return OpenAICompatibleProvider(name, base or d_base, model or d_model, key, timeout)
    if name == "anthropic":
        return AnthropicProvider(model or "claude-haiku-4-5", key, timeout, base) if key else None
    if name == "gemini":
        return GeminiProvider(model or "gemini-2.0-flash", key, timeout, base) if key else None
    logger.warning("Unknown AI_PROVIDER '%s'; running in fallback mode.", name)
    return None


def provider_status():
    p = get_provider()
    if p:
        return {"mode": "ai", "provider": p.name, "model": getattr(p, "model", ""),
                "label": f"AI mode: {p.name}"}
    return {"mode": "fallback", "provider": None, "model": "",
            "label": "Rule-based mode: no AI provider configured. Answers are computed directly from your data."}
