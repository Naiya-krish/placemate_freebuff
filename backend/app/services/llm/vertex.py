"""Vertex AI Gemini provider over the REST API.

Auth uses Application Default Credentials (ADC). Locally that is
``gcloud auth application-default login``; in production it is the Cloud Run
service identity (workload identity). A ``GOOGLE_APPLICATION_CREDENTIALS`` key
file works but is discouraged and forbidden by the production guard.
"""

from __future__ import annotations

import time
from typing import Any

import httpx

from app.core.config import settings
from app.services.llm.base import LLMMessage, LLMProviderError, LLMResult
from app.services.llm.resilience import call_with_resilience


class VertexProvider:
    name = "vertex"

    def __init__(self) -> None:
        self.project = settings.google_cloud_project
        self.location = settings.google_cloud_location
        self._credentials: Any = None

    def _access_token(self) -> str:
        if self._credentials is None:
            try:
                import google.auth
                from google.auth.transport.requests import Request as GoogleRequest
            except ImportError as exc:  # pragma: no cover - optional dependency path
                raise LLMProviderError(
                    "google-auth is required for Vertex AI. Install google-auth or use LLM_PROVIDER=mock."
                ) from exc
            scopes = ["https://www.googleapis.com/auth/cloud-platform"]
            try:
                self._credentials, detected_project = google.auth.default(scopes=scopes)
                if not self.project and detected_project:
                    self.project = detected_project
                self._credentials.refresh(GoogleRequest())
            except Exception as exc:  # pragma: no cover - requires Google credentials
                raise LLMProviderError(
                    "Vertex AI credentials are unavailable. Run `gcloud auth application-default login` "
                    "locally, or use LLM_PROVIDER=gemini with GEMINI_API_KEY."
                ) from exc
        return str(self._credentials.token)

    def _build_body(
        self, messages: list[LLMMessage], temperature: float, max_tokens: int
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
        if not self.project:
            raise LLMProviderError("GOOGLE_CLOUD_PROJECT is required for Vertex AI")
        url = (
            f"https://{self.location}-aiplatform.googleapis.com/v1/projects/{self.project}"
            f"/locations/{self.location}/publishers/google/models/{model}:generateContent"
        )
        try:
            response = httpx.post(
                url,
                json=body,
                headers={"Authorization": f"Bearer {self._access_token()}"},
                timeout=settings.llm_timeout_seconds,
            )
        except httpx.HTTPError as exc:
            raise LLMProviderError(f"Vertex AI request failed: {type(exc).__name__}") from exc
        if response.status_code >= 400:
            error = LLMProviderError(f"Vertex AI HTTP {response.status_code}")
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
                f"Vertex AI returned no candidate text ({finish or 'unknown'})"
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
