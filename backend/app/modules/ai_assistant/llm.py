"""LLM provider adapter. Add a new provider by subclassing LLMProvider and registering it in get_provider()."""
from abc import ABC, abstractmethod

import httpx
import time

from app.core.config import settings


class LLMError(Exception):
    pass


class LLMProvider(ABC):
    name = "base"

    @abstractmethod
    def generate(self, system: str, messages: list[dict]) -> str: ...


class OpenAICompatibleProvider(LLMProvider):
    """Works with any OpenAI-style /chat/completions endpoint."""

    name = "openai_compatible"

    def generate(self, system: str, messages: list[dict]) -> str:
        models = [settings.AI_MODEL] + ([settings.AI_FALLBACK_MODEL] if settings.AI_FALLBACK_MODEL else [])
        last = "unknown error"
        for model in models:
            for attempt in range(3):
                try:
                    r = httpx.post(
                        f"{settings.AI_BASE_URL.rstrip('/')}/chat/completions",
                        headers={"Authorization": f"Bearer {settings.AI_API_KEY}"},
                        json={"model": model, "temperature": 0.4, "messages": [{"role": "system", "content": system}, *messages]},
                        timeout=settings.AI_TIMEOUT_SECONDS,
                    )
                    if r.status_code in (429, 500, 502, 503, 504):
                        last = f"HTTP {r.status_code} from {model}"
                        time.sleep(2 * (attempt + 1))
                        continue
                    r.raise_for_status()
                    return r.json()["choices"][0]["message"]["content"].strip()
                except httpx.HTTPStatusError as exc:
                    raise LLMError(f"HTTP {exc.response.status_code}: {exc.response.text[:200]}") from exc
                except (httpx.HTTPError, KeyError, IndexError, ValueError) as exc:
                    last = type(exc).__name__
                    break
        raise LLMError(last)

def get_provider() -> LLMProvider | None:
    """None means demo mode (no external call is made and no AI text is fabricated)."""
    if settings.AI_PROVIDER == "openai_compatible" and settings.AI_API_KEY:
        return OpenAICompatibleProvider()
    return None
