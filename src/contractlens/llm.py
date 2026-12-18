"""LLM clients. Groq (cloud) and Ollama (100 % local) both expose an OpenAI-compatible API,
so one small client covers both. FakeLLM returns canned answers for tests and demos."""

from __future__ import annotations

import os
import re
import time
from typing import Protocol

import httpx

PROVIDERS = {
    "ollama": {
        "base_url": "http://localhost:11434/v1",
        "model": "llama3.1",
        "models": ["llama3.1", "qwen2.5"],
        "key_env": None,
    },
    "groq": {
        "base_url": "https://api.groq.com/openai/v1",
        "model": "openai/gpt-oss-120b",
        # Each model has its own free daily quota: switch model when one is exhausted.
        "models": ["openai/gpt-oss-120b", "openai/gpt-oss-20b", "qwen/qwen3.8-27b"],
        "key_env": "GROQ_API_KEY",
    },
}


MAX_RATE_LIMIT_RETRIES = 6
MAX_WAIT_SECONDS = 60  # a per-minute limit is worth waiting for; a daily quota is not


def retry_delay(response: httpx.Response, default: float = 10.0) -> float:
    """Seconds to wait after HTTP 429, from the Retry-After header or the error message."""
    header = response.headers.get("retry-after")
    if header:
        try:
            return float(header) + 0.5
        except ValueError:
            pass
    match = re.search(r"try again in (?:(\d+)h)?(?:(\d+)m)?(?:([\d.]+)s)?", response.text)
    if match and any(match.groups()):
        hours, minutes, seconds = (float(g) if g else 0.0 for g in match.groups())
        return hours * 3600 + minutes * 60 + seconds + 0.5
    return default


def _format_wait(seconds: float) -> str:
    minutes = round(seconds / 60)
    return f"{minutes // 60} h {minutes % 60:02d}" if minutes >= 60 else f"{max(minutes, 1)} min"


class LLMError(RuntimeError):
    """The model could not be reached or refused the request (bad key, unknown model...)."""


class LLM(Protocol):
    name: str

    def complete_json(self, system: str, user: str) -> str:
        """Return the model's answer, which should be a JSON object."""


class OpenAICompatibleLLM:
    def __init__(self, provider: str = "ollama", model: str | None = None, timeout: float = 120):
        if provider not in PROVIDERS:
            raise ValueError(f"Unknown provider '{provider}'. Choose from {list(PROVIDERS)}")
        config = PROVIDERS[provider]
        self.provider = provider
        self.model = model or config["model"]
        self.name = f"{provider}:{self.model}"
        headers = {}
        if config["key_env"]:
            key = os.getenv(config["key_env"])
            if not key:
                raise LLMError(f"Set {config['key_env']} (see .env.example) to use {provider}")
            headers["Authorization"] = f"Bearer {key}"
        self._client = httpx.Client(base_url=config["base_url"], headers=headers, timeout=timeout)

    def complete_json(self, system: str, user: str) -> str:
        payload = {
            "model": self.model,
            "temperature": 0,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        for _ in range(MAX_RATE_LIMIT_RETRIES):
            response = self._client.post("/chat/completions", json=payload)
            if response.status_code != 429:
                break
            delay = retry_delay(response)
            if delay > MAX_WAIT_SECONDS:
                raise LLMError(
                    f"Quota reached for {self.name}: the API asks to wait about {_format_wait(delay)}. "
                    "Choose another model or try again later."
                )
            # Free tiers allow a few requests per minute: wait as long as the API asks.
            time.sleep(delay)
        if response.is_error:
            try:
                detail = response.json()["error"]["message"]
            except (ValueError, KeyError, TypeError):
                detail = response.text[:300]
            raise LLMError(f"{self.name} answered HTTP {response.status_code}: {detail}")
        return response.json()["choices"][0]["message"]["content"]


class FakeLLM:
    """Returns pre-written answers in order. Used by tests and the offline demo."""

    name = "fake"

    def __init__(self, answers: list[str]):
        self._answers = list(answers)
        self.calls: list[tuple[str, str]] = []

    def complete_json(self, system: str, user: str) -> str:
        self.calls.append((system, user))
        return self._answers.pop(0) if self._answers else '{"items": []}'
