"""Provider factory: resolves an AIConfig role to an adapter instance.

Adapters are cached by their full identity (provider, model, endpoint/key) so
workspaces with different settings never share the wrong client.
"""

from functools import lru_cache
from typing import Literal

from app.providers.base import EmbeddingProvider, LLMProvider, split_model_string
from app.providers.config import AIConfig

LLMRole = Literal["chat", "enrichment", "fast", "agent"]


OPENAI_COMPAT_BASES = {
    "openrouter": "https://openrouter.ai/api/v1",
    "openai": "https://api.openai.com/v1",
}


@lru_cache(maxsize=32)
def _llm(provider: str, model: str, endpoint: str, api_key: str | None) -> LLMProvider:
    if provider == "ollama":
        from app.providers.ollama import OllamaLLM

        return OllamaLLM(model, endpoint)
    if provider == "anthropic":
        from app.providers.anthropic import AnthropicLLM

        return AnthropicLLM(model, api_key)
    if provider in OPENAI_COMPAT_BASES:
        from app.providers.openai_compat import OpenAICompatLLM

        return OpenAICompatLLM(model, endpoint, api_key, provider.capitalize())
    raise ValueError(f"Unknown LLM provider '{provider}'.")


def get_llm(role: LLMRole, config: AIConfig) -> LLMProvider:
    model_string = {
        "chat": config.model_chat,
        "enrichment": config.model_enrichment,
        "fast": config.model_fast,
        "agent": config.model_agent,
    }[role]
    provider, model = split_model_string(model_string)
    endpoint = OPENAI_COMPAT_BASES.get(provider, config.ollama_base_url)
    api_key = {
        "anthropic": config.anthropic_api_key,
        "openrouter": config.openrouter_api_key,
        "openai": config.openai_api_key,
    }.get(provider)
    return _llm(provider, model, endpoint, api_key)


@lru_cache(maxsize=8)
def _embedder(
    provider: str, model: str, dimensions: int, ollama_base_url: str, voyage_api_key: str | None
) -> EmbeddingProvider:
    if provider == "ollama":
        from app.providers.ollama import OllamaEmbeddings

        return OllamaEmbeddings(model, dimensions, ollama_base_url)
    if provider == "voyage":
        from app.providers.voyage import VoyageEmbeddings

        return VoyageEmbeddings(model, dimensions, voyage_api_key)
    raise ValueError(f"Unknown embedding provider '{provider}'.")


def get_embedder(config: AIConfig) -> EmbeddingProvider:
    provider, model = split_model_string(config.embedding_model)
    return _embedder(
        provider, model, config.embedding_dim, config.ollama_base_url, config.voyage_api_key
    )
