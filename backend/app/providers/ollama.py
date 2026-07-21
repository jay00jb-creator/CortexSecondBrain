"""Ollama adapter — local models over a configurable Ollama server."""

import json
from collections.abc import Iterator

import httpx
from pydantic import BaseModel, ValidationError

from app.core.logging import get_logger
from app.providers.base import CompletionRequest, ProviderError

log = get_logger("providers.ollama")

CONNECT_TIMEOUT = 10.0
# CPU inference on small hardware is slow — generous read timeouts.
COMPLETION_TIMEOUT = httpx.Timeout(300.0, connect=CONNECT_TIMEOUT)
EMBED_TIMEOUT = httpx.Timeout(120.0, connect=CONNECT_TIMEOUT)


class OllamaLLM:
    def __init__(self, model: str, base_url: str):
        self.model_id = model
        self._base = base_url.rstrip("/")

    def _chat_payload(self, request: CompletionRequest, stream: bool) -> dict:
        messages = [{"role": "system", "content": request.system}] + [
            {"role": m.role, "content": m.content} for m in request.messages
        ]
        return {
            "model": self.model_id,
            "messages": messages,
            "stream": stream,
            "options": {
                "temperature": request.temperature,
                "num_predict": request.max_tokens,
            },
        }

    def complete(self, request: CompletionRequest) -> str:
        try:
            response = httpx.post(
                f"{self._base}/api/chat",
                json=self._chat_payload(request, stream=False),
                timeout=COMPLETION_TIMEOUT,
            )
            response.raise_for_status()
            return response.json()["message"]["content"]
        except (httpx.HTTPError, KeyError) as exc:
            raise ProviderError(f"Ollama completion failed: {exc}") from exc

    def stream(self, request: CompletionRequest) -> Iterator[str]:
        try:
            with httpx.stream(
                "POST",
                f"{self._base}/api/chat",
                json=self._chat_payload(request, stream=True),
                timeout=COMPLETION_TIMEOUT,
            ) as response:
                response.raise_for_status()
                for line in response.iter_lines():
                    if not line:
                        continue
                    payload = json.loads(line)
                    if payload.get("done"):
                        break
                    delta = payload.get("message", {}).get("content", "")
                    if delta:
                        yield delta
        except httpx.HTTPError as exc:
            raise ProviderError(f"Ollama streaming failed: {exc}") from exc

    def structured(self, request: CompletionRequest, schema: type[BaseModel]) -> BaseModel:
        """Schema-constrained generation via Ollama's `format` parameter."""
        payload = self._chat_payload(request, stream=False)
        schema_dict = schema.model_json_schema()
        # Pydantic omits defaulted fields from "required"; small models then stop
        # after the first key. Force every top-level field so the model fills them all.
        schema_dict["required"] = list(schema_dict.get("properties", {}).keys())
        payload["format"] = schema_dict
        last_error: Exception | None = None
        for attempt in range(2):
            try:
                response = httpx.post(
                    f"{self._base}/api/chat", json=payload, timeout=COMPLETION_TIMEOUT
                )
                response.raise_for_status()
                raw = response.json()["message"]["content"]
                return schema.model_validate_json(raw)
            except (httpx.HTTPError, KeyError) as exc:
                raise ProviderError(f"Ollama structured call failed: {exc}") from exc
            except ValidationError as exc:
                last_error = exc
                log.warning("ollama_structured_retry", model=self.model_id, attempt=attempt)
                payload["messages"].append(
                    {
                        "role": "user",
                        "content": f"Your JSON was invalid: {exc}. Return corrected JSON only.",
                    }
                )
        raise ProviderError(f"Ollama structured output failed validation twice: {last_error}")


class OllamaEmbeddings:
    def __init__(self, model: str, dimensions: int, base_url: str):
        self.model_id = model
        self.dimensions = dimensions
        self._base = base_url.rstrip("/")

    def _embed(self, texts: list[str]) -> list[list[float]]:
        try:
            response = httpx.post(
                f"{self._base}/api/embed",
                json={"model": self.model_id, "input": texts},
                timeout=EMBED_TIMEOUT,
            )
            response.raise_for_status()
            embeddings = response.json()["embeddings"]
        except (httpx.HTTPError, KeyError) as exc:
            raise ProviderError(f"Ollama embedding failed: {exc}") from exc
        if embeddings and len(embeddings[0]) != self.dimensions:
            raise ProviderError(
                f"Model '{self.model_id}' returned {len(embeddings[0])}-dim vectors but "
                f"the index is {self.dimensions}-dim. Pick a {self.dimensions}-dim model."
            )
        return embeddings

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        # nomic-embed-text expects task prefixes for best retrieval quality
        return self._embed([f"search_document: {t}" for t in texts])

    def embed_query(self, text: str) -> list[float]:
        return self._embed([f"search_query: {text}"])[0]
