"""Provider ports: every AI vendor sits behind these interfaces.

Model identifiers are `provider:model` strings, e.g. "ollama:qwen2.5:3b",
"anthropic:claude-haiku-4-5", "voyage:voyage-3-lite". The part before the
first colon selects the adapter; the rest is passed to the vendor verbatim.
"""

from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Protocol

from pydantic import BaseModel


class ProviderError(Exception):
    """A provider call failed after retries. Callers decide how to degrade."""


@dataclass
class ChatMessage:
    role: str  # "user" | "assistant"
    content: str


@dataclass
class CompletionRequest:
    system: str
    messages: list[ChatMessage] = field(default_factory=list)
    max_tokens: int = 1024
    temperature: float = 0.3


class LLMProvider(Protocol):
    model_id: str

    def complete(self, request: CompletionRequest) -> str: ...

    def stream(self, request: CompletionRequest) -> Iterator[str]: ...

    def structured(self, request: CompletionRequest, schema: type[BaseModel]) -> BaseModel: ...


class EmbeddingProvider(Protocol):
    model_id: str
    dimensions: int

    def embed_documents(self, texts: list[str]) -> list[list[float]]: ...

    def embed_query(self, text: str) -> list[float]: ...


def sanitize_api_key(raw: str) -> str:
    """Normalize a pasted API key so it survives the trip into an HTTP header.

    Users paste keys with trailing newlines, surrounding quotes, or a copied
    "Bearer " prefix — any of which silently produces a malformed/missing
    Authorization header at the provider. Strip all of that, then reject keys
    that still contain characters a header value can't safely carry.
    """
    key = raw.strip().strip('"').strip("'").strip()
    if key.lower().startswith("bearer "):
        key = key[7:].strip()
    if not key:
        raise ValueError("API key is empty after removing whitespace.")
    if any(ch.isspace() or ord(ch) < 32 or ord(ch) > 126 for ch in key):
        raise ValueError(
            "API key contains whitespace or non-ASCII characters — "
            "it was likely copied incompletely or with extra text. Paste the key exactly as issued."
        )
    return key


def split_model_string(model_string: str) -> tuple[str, str]:
    """"ollama:qwen2.5:3b" → ("ollama", "qwen2.5:3b")."""
    provider, _, model = model_string.partition(":")
    if not provider or not model:
        raise ValueError(
            f"Invalid model string '{model_string}' — expected 'provider:model', "
            "e.g. 'ollama:qwen2.5:3b'."
        )
    return provider.lower(), model
