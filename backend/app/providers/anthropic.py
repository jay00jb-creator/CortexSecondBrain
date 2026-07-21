"""Anthropic (Claude) adapter — optional, activates when ANTHROPIC_API_KEY is set."""

import json
from collections.abc import Iterator

import httpx
from pydantic import BaseModel, ValidationError

from app.providers.base import CompletionRequest, ProviderError, sanitize_api_key

API_URL = "https://api.anthropic.com/v1/messages"
TIMEOUT = httpx.Timeout(120.0, connect=10.0)


class AnthropicLLM:
    def __init__(self, model: str, api_key: str | None):
        self.model_id = model
        if not api_key:
            raise ProviderError("Anthropic API key is not configured (Settings → AI Models).")
        try:
            api_key = sanitize_api_key(api_key)
        except ValueError as exc:
            raise ProviderError(f"Anthropic: {exc}") from exc
        self._headers = {
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }

    def _payload(self, request: CompletionRequest, stream: bool) -> dict:
        return {
            "model": self.model_id,
            "system": request.system,
            "messages": [{"role": m.role, "content": m.content} for m in request.messages],
            "max_tokens": request.max_tokens,
            "temperature": request.temperature,
            "stream": stream,
        }

    def complete(self, request: CompletionRequest) -> str:
        try:
            response = httpx.post(
                API_URL, headers=self._headers, json=self._payload(request, False), timeout=TIMEOUT
            )
            response.raise_for_status()
            return "".join(
                block["text"] for block in response.json()["content"] if block["type"] == "text"
            )
        except (httpx.HTTPError, KeyError) as exc:
            raise ProviderError(f"Anthropic completion failed: {exc}") from exc

    def stream(self, request: CompletionRequest) -> Iterator[str]:
        try:
            with httpx.stream(
                "POST", API_URL, headers=self._headers,
                json=self._payload(request, True), timeout=TIMEOUT,
            ) as response:
                response.raise_for_status()
                for line in response.iter_lines():
                    if not line.startswith("data:"):
                        continue
                    event = json.loads(line[5:].strip())
                    if event.get("type") == "content_block_delta":
                        delta = event.get("delta", {})
                        if delta.get("type") == "text_delta":
                            yield delta["text"]
        except httpx.HTTPError as exc:
            raise ProviderError(f"Anthropic streaming failed: {exc}") from exc

    def structured(self, request: CompletionRequest, schema: type[BaseModel]) -> BaseModel:
        schema_json = json.dumps(schema.model_json_schema())
        augmented = CompletionRequest(
            system=request.system
            + "\n\nRespond ONLY with a single JSON object matching this JSON Schema, no prose:\n"
            + schema_json,
            messages=request.messages,
            max_tokens=request.max_tokens,
            temperature=0.0,
        )
        raw = self.complete(augmented)
        raw = raw.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        try:
            return schema.model_validate_json(raw)
        except ValidationError as exc:
            raise ProviderError(f"Anthropic structured output failed validation: {exc}") from exc
