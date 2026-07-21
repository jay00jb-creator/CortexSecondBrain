"""OpenAI-compatible chat adapter — covers OpenRouter, OpenAI, and any endpoint
speaking the /chat/completions protocol (vLLM, LM Studio, Groq, ...)."""

import json
from collections.abc import Iterator

import httpx
from pydantic import BaseModel, ValidationError

from app.core.logging import get_logger
from app.providers.base import CompletionRequest, ProviderError, sanitize_api_key

log = get_logger("providers.openai_compat")

TIMEOUT = httpx.Timeout(180.0, connect=10.0)


class OpenAICompatLLM:
    def __init__(self, model: str, base_url: str, api_key: str | None, provider_name: str):
        self.model_id = model
        self._base = base_url.rstrip("/")
        self._provider = provider_name
        if not api_key:
            raise ProviderError(
                f"{provider_name} API key is not configured (Settings → AI Models)."
            )
        try:
            api_key = sanitize_api_key(api_key)
        except ValueError as exc:
            raise ProviderError(f"{provider_name}: {exc}") from exc
        self._headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            # OpenRouter attribution headers (harmless for other providers)
            "X-Title": "Cortex Second Brain",
        }

    def _payload(self, request: CompletionRequest, stream: bool) -> dict:
        messages = [{"role": "system", "content": request.system}] + [
            {"role": m.role, "content": m.content} for m in request.messages
        ]
        return {
            "model": self.model_id,
            "messages": messages,
            "max_tokens": request.max_tokens,
            "temperature": request.temperature,
            "stream": stream,
        }

    def complete(self, request: CompletionRequest) -> str:
        try:
            response = httpx.post(
                f"{self._base}/chat/completions",
                headers=self._headers,
                json=self._payload(request, stream=False),
                timeout=TIMEOUT,
            )
            response.raise_for_status()
            return response.json()["choices"][0]["message"]["content"] or ""
        except (httpx.HTTPError, KeyError, IndexError) as exc:
            raise ProviderError(f"{self._provider} completion failed: {_detail(exc)}") from exc

    def stream(self, request: CompletionRequest) -> Iterator[str]:
        try:
            with httpx.stream(
                "POST",
                f"{self._base}/chat/completions",
                headers=self._headers,
                json=self._payload(request, stream=True),
                timeout=TIMEOUT,
            ) as response:
                response.raise_for_status()
                for line in response.iter_lines():
                    if not line.startswith("data:"):
                        continue
                    raw = line[5:].strip()
                    if raw == "[DONE]":
                        break
                    try:
                        chunk = json.loads(raw)
                        delta = chunk["choices"][0].get("delta", {}).get("content")
                        if delta:
                            yield delta
                    except (json.JSONDecodeError, KeyError, IndexError):
                        continue  # comment/keepalive lines
        except httpx.HTTPError as exc:
            raise ProviderError(f"{self._provider} streaming failed: {_detail(exc)}") from exc

    def structured(self, request: CompletionRequest, schema: type[BaseModel]) -> BaseModel:
        """Prefer native json_schema response_format; fall back to prompt-based JSON."""
        schema_dict = schema.model_json_schema()
        schema_dict["required"] = list(schema_dict.get("properties", {}).keys())
        payload = self._payload(request, stream=False)
        payload["response_format"] = {
            "type": "json_schema",
            "json_schema": {"name": "output", "schema": schema_dict, "strict": True},
        }
        try:
            response = httpx.post(
                f"{self._base}/chat/completions",
                headers=self._headers, json=payload, timeout=TIMEOUT,
            )
            if response.status_code == 400:
                # Model/provider doesn't support json_schema — prompt-based fallback
                return self._structured_fallback(request, schema, schema_dict)
            response.raise_for_status()
            raw = response.json()["choices"][0]["message"]["content"]
            return schema.model_validate_json(raw)
        except (httpx.HTTPError, KeyError, IndexError) as exc:
            raise ProviderError(f"{self._provider} structured call failed: {_detail(exc)}") from exc
        except ValidationError:
            return self._structured_fallback(request, schema, schema_dict)

    def _structured_fallback(
        self, request: CompletionRequest, schema: type[BaseModel], schema_dict: dict
    ) -> BaseModel:
        augmented = CompletionRequest(
            system=request.system
            + "\n\nRespond ONLY with a single JSON object matching this JSON Schema, no prose:\n"
            + json.dumps(schema_dict),
            messages=request.messages,
            max_tokens=request.max_tokens,
            temperature=0.0,
        )
        raw = self.complete(augmented).strip()
        raw = raw.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        try:
            return schema.model_validate_json(raw)
        except ValidationError as exc:
            raise ProviderError(
                f"{self._provider} structured output failed validation: {exc}"
            ) from exc


def _detail(exc: Exception) -> str:
    if isinstance(exc, httpx.HTTPStatusError):
        status = exc.response.status_code
        if status in (401, 403):
            return (
                f"the provider rejected the API key (HTTP {status}). "
                "Re-paste the key in Settings → AI Models."
            )
        if status == 404:
            return f"model not found (HTTP 404) — check the model id: {exc.response.text[:200]}"
        if status == 429:
            return f"rate limited or out of credits (HTTP 429): {exc.response.text[:200]}"
        return f"HTTP {status}: {exc.response.text[:300]}"
    return str(exc)
