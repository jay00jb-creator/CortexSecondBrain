"""Per-workspace AI configuration, resolved at request time.

Workspace settings (workspaces.settings["ai"]) override environment defaults,
so models and the Ollama endpoint are switchable from the UI without restarts.
The one exception is embedding_dim: pgvector column width is fixed at migration
time, so a different-dimension embedding model is rejected at save time.
"""

from dataclasses import dataclass

from app.core.config import get_settings

# Keys a workspace may override (api keys included — lab-instance convenience;
# they are masked in API responses and only admins can write them)
OVERRIDABLE_KEYS = (
    "ollama_base_url",
    "model_chat",
    "model_enrichment",
    "model_fast",
    "model_agent",
    "embedding_model",
    "anthropic_api_key",
    "openrouter_api_key",
    "openai_api_key",
    "voyage_api_key",
)


@dataclass(frozen=True)
class AIConfig:
    ollama_base_url: str
    model_chat: str
    model_enrichment: str
    model_fast: str
    model_agent: str
    embedding_model: str
    embedding_dim: int
    anthropic_api_key: str | None
    openrouter_api_key: str | None
    openai_api_key: str | None
    voyage_api_key: str | None


def resolve_ai_config(workspace_settings: dict | None) -> AIConfig:
    env = get_settings()
    overrides = (workspace_settings or {}).get("ai", {})

    def pick(key: str, default):
        value = overrides.get(key)
        return value if value not in (None, "") else default

    return AIConfig(
        ollama_base_url=str(pick("ollama_base_url", env.ollama_base_url)).rstrip("/"),
        model_chat=pick("model_chat", env.model_chat),
        model_enrichment=pick("model_enrichment", env.model_enrichment),
        model_fast=pick("model_fast", env.model_fast),
        model_agent=pick("model_agent", pick("model_chat", env.model_chat)),
        embedding_model=pick("embedding_model", env.embedding_model),
        embedding_dim=env.embedding_dim,  # fixed by the pgvector schema
        anthropic_api_key=pick("anthropic_api_key", env.anthropic_api_key) or None,
        openrouter_api_key=pick("openrouter_api_key", env.openrouter_api_key) or None,
        openai_api_key=pick("openai_api_key", env.openai_api_key) or None,
        voyage_api_key=pick("voyage_api_key", env.voyage_api_key) or None,
    )
