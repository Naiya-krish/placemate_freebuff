"""Google AI Studio (Gemini Developer API) provider using just an API key.

This is the simplest real-LLM path for people who do not have a Google Cloud
project: get a key at https://aistudio.google.com/apikey, put it in
``GEMINI_API_KEY`` and set ``LLM_PROVIDER=gemini``. Vertex AI remains the
recommended production path; the request/response shape is nearly identical.
"""

from __future__ import annotations

import time
from typing import Any

import httpx

from app.core.config import settings
from app.services.llm.base import LLMMessage, LLMProviderError, LLMResult
from app.services.llm.resilience import call_with_resilience

BASE_URL = "https://generativelanguage.googleapis.com/v1beta"


class GeminiProvider:
    name = "gemini"

    def __init__(self) -> None:
        self.api_key = settings.gemini_api_key or settings.llm_api_key
        if not self.api_key:
            raise LLMProviderError(
                "GEMINI_API_KEY (or LLM_API_KEY) is required for LLM_PROVIDER=gemini. "
                "Create one at https://aistudio.google.com/apikey"
            )

    @staticmethod
    def _build_body(
        messages: list[LLMMessage], temperature: float, max_tokens: int
    ) -> dict[str, Any]:
        system_parts = [m.content for m in messages if m.role == "system"]
        contents = [
            {"role": "user", "parts": [{"text": m.content}]} for m in messages if m.role != "system"
        ]
        body: dict[str, Any] = {
            "contents": contents,
            "generationConfig": {
                "temperature": temperature,
                "maxOutputTokens": max_tokens,
                "responseMimeType": "application/json",
            },
        }
        if system_parts:
            body["systemInstruction"] = {"parts": [{"text": "\n\n".join(system_parts)}]}
        return body

    def _post(self, model: str, body: dict[str, Any]) -> dict[str, Any]:
        url = f"{BASE_URL}/models/{model}:generateContent"
        try:
            response = httpx.post(
                url,
                json=body,
                headers={"x-goog-api-key": self.api_key},
                timeout=settings.llm_timeout_seconds,
            )
        except httpx.HTTPError as exc:
            raise LLMProviderError(f"Gemini request failed: {type(exc).__name__}") from exc
        if response.status_code >= 400:
            error = LLMProviderError(f"Gemini HTTP {response.status_code}")
            error.status_code = response.status_code  # type: ignore[attr-defined]
            try:
                error.retry_after = float(response.headers.get("retry-after", "0")) or None  # type: ignore[attr-defined]
            except ValueError:
                pass
            raise error
        return response.json()

    def generate(
        self,
        messages: list[LLMMessage],
        *,
        model: str,
        temperature: float,
        max_tokens: int,
        task: str = "",
        variables: dict[str, Any] | None = None,
    ) -> LLMResult:
        started = time.perf_counter()
        body = self._build_body(messages, temperature, max_tokens)
        data = call_with_resilience(lambda: self._post(model, body), provider=self.name)
        try:
            text = data["candidates"][0]["content"]["parts"][0]["text"]
        except (KeyError, IndexError) as exc:
            finish = ""
            try:
                finish = data["candidates"][0].get("finishReason", "")
            except (KeyError, IndexError):
                pass
            raise LLMProviderError(
                f"Gemini returned no candidate text ({finish or 'unknown'})"
            ) from exc
        usage = data.get("usageMetadata", {})
        return LLMResult(
            text=text,
            model=model,
            input_tokens=int(usage.get("promptTokenCount", 0)),
            output_tokens=int(usage.get("candidatesTokenCount", 0)),
            provider=self.name,
            latency_ms=int((time.perf_counter() - started) * 1000),
            raw={"safetyRatings": data["candidates"][0].get("safetyRatings", [])},
        )
