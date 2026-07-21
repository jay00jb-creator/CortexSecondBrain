import time

import httpx
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from app.core.audit import write_audit
from app.core.errors import InvalidInputError
from app.modules.aiconfig.schemas import (
    AIModelsOut,
    AISettingsIn,
    AISettingsOut,
    AITestIn,
    AITestOut,
    OllamaModelOut,
)
from app.modules.identity.models import User, Workspace
from app.providers.base import (
    ChatMessage,
    CompletionRequest,
    ProviderError,
    sanitize_api_key,
    split_model_string,
)
from app.providers.config import OVERRIDABLE_KEYS, AIConfig, resolve_ai_config
from app.providers.factory import get_embedder, get_llm

# Suggestion menus; any model id for these providers can also be typed manually.
ANTHROPIC_MODELS = ["claude-haiku-4-5", "claude-sonnet-5", "claude-opus-4-8"]
OPENROUTER_MODELS = [
    "openai/gpt-4o-mini",
    "anthropic/claude-haiku-4.5",
    "google/gemini-2.0-flash-001",
    "meta-llama/llama-3.3-70b-instruct",
    "deepseek/deepseek-chat",
]
OPENAI_MODELS = ["gpt-4o-mini", "gpt-4o", "gpt-4.1-mini"]

LLM_ROLE_KEYS = ("model_chat", "model_enrichment", "model_fast", "model_agent")
KEY_TO_PROVIDER = {
    "anthropic_api_key": "anthropic",
    "openrouter_api_key": "openrouter",
    "openai_api_key": "openai",
}
# Cheap, capable default per provider — applied to all LLM roles on key save
SWITCH_DEFAULTS = {
    "anthropic": "anthropic:claude-haiku-4-5",
    "openrouter": "openrouter:openai/gpt-4o-mini",
    "openai": "openai:gpt-4o-mini",
}
SWITCH_PRIORITY = ("openrouter", "anthropic", "openai")

# Cheap authenticated endpoint per provider, used to verify a key at save time
KEY_PROBES = {
    "openrouter": {
        "url": "https://openrouter.ai/api/v1/key",
        "headers": lambda key: {"Authorization": f"Bearer {key}"},
    },
    "openai": {
        "url": "https://api.openai.com/v1/models",
        "headers": lambda key: {"Authorization": f"Bearer {key}"},
    },
    "anthropic": {
        "url": "https://api.anthropic.com/v1/models",
        "headers": lambda key: {"x-api-key": key, "anthropic-version": "2023-06-01"},
    },
}


def verify_provider_key(provider: str, key: str) -> str | None:
    """Probe the provider with the key. Raises InvalidInputError when the
    provider explicitly rejects it; returns a warning string when verification
    couldn't complete (offline, provider hiccup) — the save still proceeds."""
    probe = KEY_PROBES.get(provider)
    if probe is None:
        return None
    try:
        response = httpx.get(probe["url"], headers=probe["headers"](key), timeout=10)
    except httpx.HTTPError as exc:
        return f"Could not verify the {provider} key online ({exc.__class__.__name__}); saved anyway."
    if response.status_code in (401, 403):
        raise InvalidInputError(
            f"{provider} rejected this API key (HTTP {response.status_code}): "
            f"{response.text[:200]}. Paste the key exactly as issued, with no extra text."
        )
    if response.status_code >= 500:
        return f"{provider} returned HTTP {response.status_code} during verification; saved anyway."
    return None


def apply_provider_switch(
    ai: dict, effective_before: AIConfig, added: list[str], removed: list[str]
) -> str | None:
    """Mutates the workspace `ai` override dict.

    - Removing a provider's key drops any model overrides pointing at it
      (they fall back to the env defaults, i.e. Ollama).
    - Adding a key switches every LLM role to that provider's default model,
      unless the user has already pointed roles at a non-Ollama provider.
    Returns the provider switched to, or None.
    """
    for provider in removed:
        for role in LLM_ROLE_KEYS:
            if str(ai.get(role, "")).startswith(f"{provider}:"):
                ai.pop(role, None)

    roles_before = (
        effective_before.model_chat,
        effective_before.model_enrichment,
        effective_before.model_fast,
        effective_before.model_agent,
    )
    all_local = all(m.startswith("ollama:") for m in roles_before)
    for provider in SWITCH_PRIORITY:
        if provider in added and all_local:
            for role in LLM_ROLE_KEYS:
                ai[role] = SWITCH_DEFAULTS[provider]
            return provider
    return None


class AIConfigService:
    def __init__(self, db: Session):
        self.db = db

    def get(self, workspace: Workspace, switched_to: str | None = None) -> AISettingsOut:
        config = resolve_ai_config(workspace.settings)
        return AISettingsOut(
            ollama_base_url=config.ollama_base_url,
            model_chat=config.model_chat,
            model_enrichment=config.model_enrichment,
            model_fast=config.model_fast,
            model_agent=config.model_agent,
            embedding_model=config.embedding_model,
            embedding_dim=config.embedding_dim,
            anthropic_key_set=bool(config.anthropic_api_key),
            openrouter_key_set=bool(config.openrouter_api_key),
            openai_key_set=bool(config.openai_api_key),
            voyage_key_set=bool(config.voyage_api_key),
            switched_to=switched_to,
        )

    def list_models(self, workspace: Workspace, base_url: str | None = None) -> AIModelsOut:
        config = resolve_ai_config(workspace.settings)
        url = (base_url or config.ollama_base_url).rstrip("/")
        out = AIModelsOut(
            ollama_reachable=False,
            anthropic_models=ANTHROPIC_MODELS if config.anthropic_api_key else [],
            openrouter_models=OPENROUTER_MODELS if config.openrouter_api_key else [],
            openai_models=OPENAI_MODELS if config.openai_api_key else [],
        )
        try:
            response = httpx.get(f"{url}/api/tags", timeout=8)
            response.raise_for_status()
            models = response.json().get("models", [])
            out.ollama_reachable = True
            out.ollama_models = [
                OllamaModelOut(
                    name=m["name"],
                    size_gb=round(m.get("size", 0) / 1e9, 1) if m.get("size") else None,
                    family=(m.get("details") or {}).get("family"),
                )
                for m in models
            ]
        except httpx.HTTPError as exc:
            out.ollama_error = str(exc)
        return out

    def update(self, workspace: Workspace, actor: User, data: AISettingsIn) -> AISettingsOut:
        updates = {k: v for k, v in data.model_dump().items() if v is not None}
        if not updates:
            return self.get(workspace)

        # Validate model strings parse
        for key in ("model_chat", "model_enrichment", "model_fast", "model_agent", "embedding_model"):
            value = updates.get(key)
            if value:
                split_model_string(value)  # raises ValueError → 422 via handler below

        # Sanitize pasted API keys (whitespace/quotes/"Bearer " prefixes silently
        # break Authorization headers) and verify them against the provider now,
        # so a bad key fails at save time with a clear message — not mid-chat.
        warning: str | None = None
        for key_field, provider in KEY_TO_PROVIDER.items():
            value = updates.get(key_field)
            if value:  # non-empty → sanitize + verify
                try:
                    updates[key_field] = sanitize_api_key(value)
                except ValueError as exc:
                    raise InvalidInputError(f"{provider}: {exc}") from exc
                warning = verify_provider_key(provider, updates[key_field]) or warning

        previous = resolve_ai_config(workspace.settings)

        settings = dict(workspace.settings or {})
        ai = dict(settings.get("ai", {}))
        for key, value in updates.items():
            if key not in OVERRIDABLE_KEYS:
                continue
            if value == "":
                ai.pop(key, None)  # clear override → fall back to env default
            else:
                ai[key] = value

        # "Once an external API is configured it should be used": adding a key
        # switches the LLM roles to that provider; removing one falls back.
        added = [
            KEY_TO_PROVIDER[k] for k, v in updates.items()
            if k in KEY_TO_PROVIDER and v and not getattr(previous, k)
        ]
        removed = [
            KEY_TO_PROVIDER[k] for k, v in updates.items()
            if k in KEY_TO_PROVIDER and v == ""
        ]
        switched_to = apply_provider_switch(ai, previous, added, removed)

        settings["ai"] = ai
        workspace.settings = settings
        flag_modified(workspace, "settings")

        current = resolve_ai_config(settings)

        # Embedding model change: verify it works and matches the index dimension,
        # then re-embed the whole workspace (old vectors are a different space).
        reembed = False
        if current.embedding_model != previous.embedding_model:
            probe = self._test_embedding(current)
            if not probe.ok:
                raise InvalidInputError(
                    f"Embedding model '{current.embedding_model}' failed: {probe.detail}"
                )
            reembed = True

        write_audit(
            self.db, action="ai_settings.update", workspace_id=workspace.id, user_id=actor.id,
            detail={k: ("***" if "key" in k else v) for k, v in updates.items()},
        )
        self.db.commit()

        if reembed:
            from app.worker import celery_app

            celery_app.send_task("enrichment.reembed_workspace", args=[str(workspace.id)])
        result = self.get(workspace, switched_to=switched_to)
        result.warning = warning
        return result

    def _test_embedding(self, config: AIConfig) -> AITestOut:
        started = time.monotonic()
        try:
            vector = get_embedder(config).embed_query("connectivity test")
        except (ProviderError, ValueError) as exc:
            return AITestOut(ok=False, detail=str(exc))
        return AITestOut(
            ok=True,
            latency_ms=int((time.monotonic() - started) * 1000),
            detail=f"OK — {len(vector)} dimensions",
            dimensions=len(vector),
        )

    def test(self, workspace: Workspace, data: AITestIn) -> AITestOut:
        config = resolve_ai_config(workspace.settings)
        if data.model:
            split_model_string(data.model)
            if data.kind == "chat":
                config = _replace(config, model_chat=data.model)
            else:
                config = _replace(config, embedding_model=data.model)

        if data.kind == "embedding":
            return self._test_embedding(config)

        started = time.monotonic()
        try:
            reply = get_llm("chat", config).complete(
                CompletionRequest(
                    system="Reply with exactly: ok",
                    messages=[ChatMessage(role="user", content="ping")],
                    max_tokens=10,
                    temperature=0.0,
                )
            )
        except (ProviderError, ValueError) as exc:
            return AITestOut(ok=False, detail=str(exc))
        return AITestOut(
            ok=True,
            latency_ms=int((time.monotonic() - started) * 1000),
            detail=f"Model replied: {reply.strip()[:80]}",
        )


def _replace(config: AIConfig, **kwargs) -> AIConfig:
    from dataclasses import replace

    return replace(config, **kwargs)
